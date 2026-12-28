"""Tests for erasing a user."""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime

import httpx2
import psycopg
import pytest
from fastapi.testclient import TestClient

from shield import main
from shield.call_log import log_call
from shield.consent import give_consent, withdraw_consent
from shield.llm_client import make_client

KEY = "fake-key-for-tests-only-0123456789"
client = TestClient(main.app, headers={"Authorization": f"Bearer {KEY}"})


@pytest.fixture(autouse=True)
def llm_calls(database, monkeypatch):
    """A pretend LLM. The list holds one entry for each time it was called."""
    calls = []

    def answer(request):
        calls.append(1)
        return httpx2.Response(200, json={"choices": [{"message": {"content": "ok"}}]})

    monkeypatch.setattr(
        main, "llm", make_client(main.settings, transport=httpx2.MockTransport(answer))
    )
    return calls


def erase(user_id="user-1"):
    return client.delete("/users", headers={"X-User-Id": user_id})


def chat(user_id="user-1"):
    return client.post(
        "/v1/chat/completions",
        json={"messages": [{"role": "user", "content": "pan ABCPK1234F"}]},
        headers={"X-User-Id": user_id, "X-Purpose": "loan_support"},
    )


def rows_of(database, user_id):
    """How many rows (consents, calls) this user has."""
    return database.execute(
        """
        SELECT (SELECT count(*) FROM consents WHERE user_id = %(id)s),
               (SELECT count(*) FROM calls WHERE user_id = %(id)s)
        """,
        {"id": user_id},
    ).fetchone()


def fill(database, user_id):
    """Two active consents, one withdrawn, and two calls."""
    for purpose in ("loan_support", "marketing", "surveys"):
        give_consent(database, user_id, purpose)
    withdraw_consent(database, user_id, "surveys")
    log_call(database, user_id, "loan_support", "answered", {"[PAN_1]": "ABCPK1234F"})
    log_call(database, user_id, "surveys", "no_consent")


def test_only_this_user_is_erased(database):
    for user_id in ("user-1", "user-10", "USER-1"):
        fill(database, user_id)
    response = erase("user-1")
    assert response.status_code == 200
    assert response.json()["erased"] == {"consents": 3, "calls": 2}
    assert rows_of(database, "user-1") == (0, 0)
    assert rows_of(database, "user-10") == rows_of(database, "USER-1") == (3, 2)


def test_receipt_matches_our_copy(database):
    fill(database, "user-1")
    # Ask the database for the time. Its clock can differ a little from the computer's.
    [before] = database.execute("SELECT now()").fetchone()
    receipt = erase().json()
    [after] = database.execute("SELECT now()").fetchone()
    assert set(receipt) == {"receipt_id", "erased_at", "erased"}
    assert before <= datetime.fromisoformat(receipt["erased_at"]) <= after
    [copy] = database.execute("SELECT id, erased_at, consents, calls FROM receipts").fetchall()
    assert str(copy[0]) == receipt["receipt_id"]
    assert copy[1] == datetime.fromisoformat(receipt["erased_at"])
    assert copy[2:] == (3, 2)


def test_every_erasure_gets_its_own_receipt(database):
    assert erase().json()["receipt_id"] != erase().json()["receipt_id"]


def test_erasing_again_is_fine(database):
    # The app may not have received our first answer, so it must be able to repeat it.
    fill(database, "user-1")
    erase()
    response = erase()
    assert response.status_code == 200
    assert response.json()["erased"] == {"consents": 0, "calls": 0}


def test_erased_user_must_agree_again(database, llm_calls):
    give_consent(database, "user-1", "loan_support")
    assert chat().status_code == 200
    erase()
    assert chat().status_code == 403
    assert len(llm_calls) == 1


def test_erasing_needs_the_key_and_a_user(database):
    fill(database, "user-1")
    wrong_key = {"Authorization": "Bearer wrong", "X-User-Id": "user-1"}
    assert client.delete("/users", headers=wrong_key).status_code == 401
    assert client.delete("/users").status_code == 422
    assert rows_of(database, "user-1") == (3, 2)


def test_erasure_happens_completely_or_not_at_all(database):
    fill(database, "user-1")
    database.execute("ALTER TABLE calls RENAME TO calls_away")
    try:
        with pytest.raises(psycopg.Error), main.pool.connection() as connection:
            main.erase_user(connection, "user-1")
    finally:
        database.execute("ALTER TABLE calls_away RENAME TO calls")
    assert rows_of(database, "user-1") == (3, 2)


def test_nothing_is_erased_without_a_receipt(database):
    fill(database, "user-1")
    database.execute("ALTER TABLE receipts RENAME TO receipts_away")
    try:
        with pytest.raises(psycopg.Error), main.pool.connection() as connection:
            main.erase_user(connection, "user-1")
    finally:
        database.execute("ALTER TABLE receipts_away RENAME TO receipts")
    assert rows_of(database, "user-1") == (3, 2)


def test_user_erased_during_masking(database, llm_calls, monkeypatch):
    real_mask = main.mask

    def erase_and_mask(texts):
        erase()
        return real_mask(texts)

    give_consent(database, "user-1", "loan_support")
    monkeypatch.setattr(main, "mask", erase_and_mask)
    assert chat().status_code == 403
    assert llm_calls == []


def test_erasure_waits_for_a_call_that_is_being_saved(database):
    give_consent(database, "user-1", "loan_support")
    with ThreadPoolExecutor(1) as threads:
        with main.pool.connection() as connection:
            assert main.has_consent(connection, "user-1", "loan_support")
            answer = threads.submit(erase)
            with pytest.raises(TimeoutError):
                answer.result(timeout=0.3)
            log_call(connection, "user-1", "loan_support", "started")
        assert answer.result(timeout=5).json()["erased"] == {"consents": 1, "calls": 1}
    assert rows_of(database, "user-1") == (0, 0)


def test_consent_withdrawn_during_masking(database, llm_calls, monkeypatch):
    real_mask = main.mask

    def withdraw_and_mask(texts):
        withdraw_consent(database, "user-1", "loan_support")
        return real_mask(texts)

    give_consent(database, "user-1", "loan_support")
    monkeypatch.setattr(main, "mask", withdraw_and_mask)
    assert chat().status_code == 403
    assert llm_calls == []
    assert database.execute("SELECT status FROM calls").fetchall() == [("no_consent",)]


def test_user_erased_while_the_llm_answers(database, monkeypatch):
    def erase_and_answer(request):
        erase()
        return httpx2.Response(200, json={"choices": [{"message": {"content": "ok"}}]})

    transport = httpx2.MockTransport(erase_and_answer)
    monkeypatch.setattr(main, "llm", make_client(main.settings, transport=transport))
    give_consent(database, "user-1", "loan_support")
    assert chat().status_code == 200
    # Noting the end of the call must not bring the row back.
    assert rows_of(database, "user-1") == (0, 0)
