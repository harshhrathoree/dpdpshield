"""Checks giving, withdrawing and looking up consent, with the test database."""

from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient

from shield import main
from shield.consent import give_consent, has_consent, withdraw_consent

KEY = "fake-key-for-tests-only-0123456789"  # the same as in conftest.py


client = TestClient(main.app, headers={"Authorization": f"Bearer {KEY}"})
pytestmark = pytest.mark.usefixtures("database")


def headers(user_id="user-1", purpose="loan_support"):
    return {"X-User-Id": user_id, "X-Purpose": purpose}


def test_nobody_has_consent_at_first(database):
    assert not has_consent(database, "user-1", "loan_support")


def test_consent_counts_only_for_this_user_and_this_purpose(database):
    give_consent(database, "user-1", "loan_support")
    assert has_consent(database, "user-1", "loan_support")
    assert not has_consent(database, "user-2", "loan_support")
    assert not has_consent(database, "user-1", "marketing")
    assert not has_consent(database, "USER-1", "loan_support")


def test_withdrawing_ends_only_this_consent(database):
    give_consent(database, "user-1", "loan_support")
    give_consent(database, "user-1", "marketing")
    give_consent(database, "user-2", "loan_support")
    withdraw_consent(database, "user-1", "loan_support")
    assert not has_consent(database, "user-1", "loan_support")
    assert has_consent(database, "user-1", "marketing")
    assert has_consent(database, "user-2", "loan_support")


def test_history_is_kept(database):
    give_consent(database, "user-1", "loan_support")
    give_consent(database, "user-1", "loan_support")  # changes nothing
    withdraw_consent(database, "user-1", "loan_support")
    first = database.execute("SELECT given_at, withdrawn_at FROM consents").fetchall()
    withdraw_consent(database, "user-1", "loan_support")  # changes nothing
    assert database.execute("SELECT given_at, withdrawn_at FROM consents").fetchall() == first

    give_consent(database, "user-1", "loan_support")
    assert has_consent(database, "user-1", "loan_support")
    rows = database.execute("SELECT withdrawn_at IS NULL FROM consents ORDER BY id").fetchall()
    assert rows == [(False,), (True,)]


def test_app_can_give_and_withdraw(database):
    response = client.post("/consents", headers=headers())
    assert (response.status_code, response.json()) == (
        200,
        {"purpose": "loan_support", "consent": True},
    )
    assert has_consent(database, "user-1", "loan_support")
    response = client.delete("/consents", headers=headers())
    assert (response.status_code, response.json()) == (
        200,
        {"purpose": "loan_support", "consent": False},
    )
    assert not has_consent(database, "user-1", "loan_support")


def test_same_consent_at_the_same_moment_is_saved_once(database):
    with ThreadPoolExecutor(8) as threads:
        answers = list(threads.map(lambda _: client.post("/consents", headers=headers()), range(40)))
    assert {answer.status_code for answer in answers} == {200}
    assert database.execute("SELECT count(*) FROM consents").fetchone() == (1,)


@pytest.mark.parametrize(
    "user_id",
    [
        "",
        "neha@example.com",
        "neha49@ybl",
        "9876543210",
        "919876543210",
        "98765-43210",
        "user_9876543210",
        "customer-9876543210",
        "ABCPK1234F",
        "abcpk1234f",
        "234567890124",
        "a" * 65,
        "user 1",
        "user-1\n",
    ],
)
def test_bad_user_id_is_refused_and_not_saved(database, user_id):
    response = client.post("/consents", headers=headers(user_id=user_id))
    assert response.status_code == 422
    assert user_id == "" or user_id not in response.text
    assert database.execute("SELECT count(*) FROM consents").fetchone() == (0,)


@pytest.mark.parametrize("purpose", ["", "Loan", "loan support", "call_9876543210", "a" * 51])
def test_bad_purpose_is_refused(purpose):
    assert client.post("/consents", headers=headers(purpose=purpose)).status_code == 422


@pytest.mark.parametrize("name", ["X-User-Id", "X-Purpose"])
def test_missing_header_is_refused(name):
    sent = headers()
    del sent[name]
    response = client.post("/consents", headers=sent)
    assert response.status_code == 422
    assert response.json()["detail"] == [{"loc": ["header", name], "msg": "Field required"}]


@pytest.mark.parametrize(
    "user_id",
    [
        "1",
        "user-1",
        "cust_48213",
        "20261228-0042",
        # Random IDs that look a little like PII by chance:
        "1897fd76-fc71-4298-8637-131642a0ea82",  # over half looks like a phone number
        "6300698774ae2f7887f09364",  # less than half looks like a phone number
        "eRmm0EqlTaWEITcl",  # contains the shape of an IFSC, which names no person
    ],
)
def test_usual_user_id_is_accepted(user_id):
    assert client.post("/consents", headers=headers(user_id=user_id)).status_code == 200
