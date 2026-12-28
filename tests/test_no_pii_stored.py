"""Proves that nothing from a message ends up in the database, and that an erased user is gone."""

import httpx2
import psycopg
import pytest
from fastapi.testclient import TestClient

from eval.fill_values import load_messages
from shield import main
from shield.consent import give_consent
from shield.llm_client import make_client

HEADERS = {
    "Authorization": "Bearer fake-key-for-tests-only-0123456789",
    "X-User-Id": "user-1",
    "X-Purpose": "loan_support",
}
client = TestClient(main.app, headers=HEADERS)

# Never use the exam here.
MESSAGES = load_messages("eval/messages_dev.jsonl")


def repeat_or_fail(request):
    """A pretend LLM that repeats the message, and fails now and then."""
    if len(request.content) % 5 == 0:
        return httpx2.Response(500, content=request.content)
    choice = {"message": {"content": request.content.decode()}}
    return httpx2.Response(200, json={"choices": [choice]})


def everything_in(database):
    """Every row of every table as text, also of tables we add later."""
    tables = database.execute(
        "SELECT table_name FROM information_schema.tables WHERE table_schema = 'public'"
    ).fetchall()
    rows = []
    for (table,) in tables:
        name = psycopg.sql.Identifier(table)
        rows += database.execute(psycopg.sql.SQL("SELECT t::text FROM {} t").format(name)).fetchall()
    return "\n".join(row[0] for row in rows)


@pytest.fixture
def used_database(database, monkeypatch):
    """The database after all practice messages went through the app: before the user
    agreed, while they agreed, and after they withdrew."""
    transport = httpx2.MockTransport(repeat_or_fail)
    monkeypatch.setattr(main, "llm", make_client(main.settings, transport=transport))

    def send_all():
        for message in MESSAGES:
            messages = [{"role": "user", "content": message["text"]}]
            client.post("/v1/chat/completions", json={"messages": messages})
            # A mistake that apps make: the wrong form.
            client.post("/v1/chat/completions", json={"messages": message["text"]})

    send_all()
    client.post("/consents")
    send_all()
    client.delete("/consents")
    send_all()
    return database


def test_nothing_from_a_message_is_stored(used_database):
    stored = everything_in(used_database)
    assert "loan_support" in stored  # we really are looking at the rows
    for message in MESSAGES:
        assert message["text"] not in stored
        for answer in message["answers"]:
            assert answer["value"] not in stored, message["id"]

    # And the other way round: everything that is stored is harmless.
    rows = used_database.execute(
        "SELECT user_id, purpose, status, pii_counts FROM calls"
    ).fetchall()
    assert len(rows) == 3 * len(MESSAGES)
    assert {row[2] for row in rows} == {"no_consent", "answered", "llm_failed"}
    for user_id, purpose, _, pii_counts in rows:
        assert (user_id, purpose) == ("user-1", "loan_support")
        for pii_type, count in pii_counts.items():
            assert pii_type in {"AADHAAR", "PAN", "IFSC", "PHONE", "UPI", "ACCOUNT"}
            assert isinstance(count, int)


def test_erased_user_is_in_no_table(used_database):
    give_consent(used_database, "user-2", "loan_support")
    assert "user-1" in everything_in(used_database)
    assert client.delete("/users").status_code == 200
    stored = everything_in(used_database)
    assert "user-1" not in stored
    assert "user-2" in stored


def test_no_new_column_without_thinking(database):
    # If this fails, you added a column. Make sure it can't hold PII, then add it here.
    columns = database.execute(
        """
        SELECT table_name, column_name FROM information_schema.columns
        WHERE table_schema = 'public' ORDER BY table_name, ordinal_position
        """
    ).fetchall()
    assert columns == [
        ("calls", "id"),
        ("calls", "user_id"),
        ("calls", "purpose"),
        ("calls", "created_at"),
        ("calls", "status"),
        ("calls", "pii_counts"),
        ("consents", "id"),
        ("consents", "user_id"),
        ("consents", "purpose"),
        ("consents", "given_at"),
        ("consents", "withdrawn_at"),
        ("demo_sends", "day"),
        ("demo_sends", "sends"),
        ("receipts", "id"),
        ("receipts", "erased_at"),
        ("receipts", "consents"),
        ("receipts", "calls"),
    ]
