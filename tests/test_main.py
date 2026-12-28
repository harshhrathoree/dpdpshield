"""Checks the web addresses by sending requests to the app, without a real server."""

import json
import logging

import httpx2
import psycopg
import pytest
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient

from eval.fill_values import load_messages
from shield import main
from shield.consent import give_consent, withdraw_consent
from shield.llm_client import make_client

KEY = "fake-key-for-tests-only-0123456789"  # the same as in conftest.py

client = TestClient(
    main.app,
    headers={
        "Authorization": f"Bearer {KEY}",
        "X-User-Id": "user-1",
        "X-Purpose": "loan_support",
    },
)
stranger = TestClient(main.app)  # sends no key




@pytest.fixture(autouse=True)
def consent(database):
    """Before every test, user-1 agrees to loan_support. Nobody else agrees to anything."""
    give_consent(database, "user-1", "loan_support")


class PretendLLM:
    """Remembers every request it gets, and always gives the same reply."""

    def __init__(self):
        self.received = []
        self.reply = "ok"
        self.finish_reason = "stop"
        self.status = 200
        self.before_answering = lambda: None

    def answer(self, request):
        self.received.append(json.loads(request.content))
        self.before_answering()
        if self.status != 200:
            # Some providers quote the message in their error reply.
            return httpx2.Response(self.status, content=request.content)
        choice = {"message": {"content": self.reply}, "finish_reason": self.finish_reason}
        return httpx2.Response(200, json={"choices": [choice]})


@pytest.fixture
def llm(monkeypatch):
    """Puts a pretend LLM behind the app during one test."""
    pretend = PretendLLM()
    transport = httpx2.MockTransport(pretend.answer)
    monkeypatch.setattr(main, "llm", make_client(main.settings, transport=transport))
    return pretend


def chat(*messages):
    body = {"messages": [{"role": role, "content": content} for role, content in messages]}
    return client.post("/v1/chat/completions", json=body)


def test_reply_length_limit_reaches_the_llm(llm, monkeypatch):
    chat(("user", "hello"))
    monkeypatch.setattr(main.settings, "llm_max_tokens", 300)
    chat(("user", "hello"))
    assert "max_completion_tokens" not in llm.received[0]
    assert llm.received[1]["max_completion_tokens"] == 300


def test_health_says_ok_even_without_a_key():
    response = stranger.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


@pytest.mark.parametrize(
    "header",
    [
        None,
        "",
        "Bearer",
        "Bearer ",
        KEY,  # without the word Bearer
        f"Basic {KEY}",
        "Bearer wrong",
        f"Bearer {KEY[:-1]}",
        f"Bearer {KEY}0",
        f"Bearer {KEY.upper()}",
        "Bearer é".encode(),
    ],
)
def test_missing_or_wrong_key_is_refused(llm, monkeypatch, header):
    # If the key is wrong, we don't even look at the messages.
    monkeypatch.setattr(main, "mask", lambda texts: pytest.fail("mask was called"))
    headers = {} if header is None else {"Authorization": header}
    body = {"messages": [{"role": "user", "content": "mera pan ABCPK1234F hai"}]}
    response = stranger.post("/v1/chat/completions", json=body, headers=headers)
    assert response.status_code == 401
    assert response.headers["WWW-Authenticate"] == "Bearer"
    assert KEY not in response.text
    assert llm.received == []


def test_wrong_key_is_noticed_before_a_wrong_form():
    assert stranger.post("/v1/chat/completions", json={}).status_code == 401


def test_ready_says_ready_even_without_a_key():
    response = stranger.get("/ready")
    assert response.status_code == 200
    assert response.json() == {"status": "ready"}


def test_only_health_and_ready_work_without_a_key():
    # This also covers addresses we add later, in case someone forgets the check.
    routes = [route for route in main.app.routes if isinstance(route, APIRoute)]
    protected = [route for route in routes if route.path not in ("/health", "/ready")]
    assert protected
    for route in protected:
        for method in route.methods:
            assert stranger.request(method, route.path).status_code == 401, route.path


def test_llm_gets_labels_and_the_user_gets_real_values(llm):
    llm.reply = "Aapka PAN [PAN_1] mil gaya."
    response = chat(("user", "mera pan ABCPK1234F hai"))
    assert response.status_code == 200
    assert llm.received == [
        {"model": "fake-model", "messages": [{"role": "user", "content": "mera pan [PAN_1] hai"}]}
    ]
    answer = response.json()
    assert answer["choices"] == [
        {
            "index": 0,
            "message": {"role": "assistant", "content": "Aapka PAN ABCPK1234F mil gaya."},
            "finish_reason": "stop",
        }
    ]
    assert answer["object"] == "chat.completion"
    assert answer["model"] == "fake-model"


@pytest.mark.parametrize(
    "headers", [{"X-User-Id": "user-2"}, {"X-Purpose": "marketing"}, {"X-User-Id": "USER-1"}]
)
def test_llm_is_not_called_without_consent(llm, headers):
    body = {"messages": [{"role": "user", "content": "hello"}]}
    response = client.post("/v1/chat/completions", json=body, headers=headers)
    assert response.status_code == 403
    assert response.json() == {"detail": "This user has not agreed to this purpose"}
    assert llm.received == []


def test_llm_is_not_called_after_consent_is_withdrawn(llm, database):
    assert chat(("user", "hello")).status_code == 200
    withdraw_consent(database, "user-1", "loan_support")
    assert chat(("user", "hello")).status_code == 403
    give_consent(database, "user-1", "loan_support")
    assert chat(("user", "hello")).status_code == 200
    assert len(llm.received) == 2


@pytest.mark.parametrize("name", ["X-User-Id", "X-Purpose"])
def test_chat_needs_to_know_who_and_why(llm, name):
    body = {"messages": [{"role": "user", "content": "hello"}]}
    response = client.post("/v1/chat/completions", json=body, headers={name: ""})
    assert response.status_code == 422
    assert response.json()["detail"][0]["loc"] == ["header", name]
    assert llm.received == []


def test_llm_is_not_called_when_the_database_fails(llm, monkeypatch, server_log):
    def broken_check(connection, user_id, purpose):
        raise psycopg.OperationalError(f"cannot find {user_id}")

    monkeypatch.setattr(main, "has_consent", broken_check)
    response = chat(("user", "hello"))
    assert response.status_code == 503
    assert response.json() == {"detail": "The database is not available"}
    assert llm.received == []
    assert "user-1" not in server_log.text


def logged_calls(database):
    return database.execute(
        "SELECT user_id, purpose, status, pii_counts FROM calls ORDER BY id"
    ).fetchall()


def test_every_call_is_recorded(llm, database):
    chat(("user", "pan ABCPK1234F, phone 98765 43210"), ("user", "ABCPK1234F aur 91234 56789"))
    chat(("user", "hello"))
    assert logged_calls(database) == [
        ("user-1", "loan_support", "answered", {"PAN": 1, "PHONE": 2}),
        ("user-1", "loan_support", "answered", {}),
    ]


def test_refused_call_is_recorded(llm, database):
    body = {"messages": [{"role": "user", "content": "pan ABCPK1234F"}]}
    client.post("/v1/chat/completions", json=body, headers={"X-Purpose": "marketing"})
    assert logged_calls(database) == [("user-1", "marketing", "no_consent", {})]


def test_failed_call_is_recorded(llm, database):
    chat(("user", "hello"))
    llm.status = 500
    assert chat(("user", "pan ABCPK1234F")).status_code == 502
    assert logged_calls(database) == [
        ("user-1", "loan_support", "answered", {}),
        ("user-1", "loan_support", "llm_failed", {"PAN": 1}),
    ]


def test_call_is_recorded_before_the_llm_is_called(llm, database):
    llm.before_answering = lambda: seen.extend(logged_calls(database))
    seen = []
    chat(("user", "pan ABCPK1234F"))
    assert seen == [("user-1", "loan_support", "started", {"PAN": 1})]


def test_llm_is_not_called_when_the_call_cannot_be_recorded(llm, monkeypatch):
    def broken_log(*anything):
        raise psycopg.OperationalError("the disk is full")

    monkeypatch.setattr(main, "log_call", broken_log)
    assert chat(("user", "hello")).status_code == 503
    assert llm.received == []


def test_user_gets_the_reply_even_if_the_end_cannot_be_noted(llm, database, monkeypatch):
    def broken_finish(*anything):
        raise psycopg.OperationalError("the disk is full")

    monkeypatch.setattr(main, "finish_call", broken_finish)
    assert chat(("user", "hello")).status_code == 200
    assert logged_calls(database) == [("user-1", "loan_support", "started", {})]


def test_every_message_is_masked_and_keeps_its_place(llm):
    chat(
        ("system", "Customer ka phone 98765 43210 hai"),
        ("user", "pan ABCPK1234F"),
        ("assistant", "ABCPK1234F likh liya"),
        ("user", "sahi hai"),
    )
    assert llm.received[0]["messages"] == [
        {"role": "system", "content": "Customer ka phone [PHONE_1] hai"},
        {"role": "user", "content": "pan [PAN_1]"},
        {"role": "assistant", "content": "[PAN_1] likh liya"},
        {"role": "user", "content": "sahi hai"},
    ]


def test_app_is_told_when_the_reply_was_cut_off(llm):
    llm.finish_reason = "length"
    assert chat(("user", "hello")).json()["choices"][0]["finish_reason"] == "length"


def test_one_users_values_never_reach_another_user(llm):
    chat(("user", "mera pan ABCPK1234F hai"))
    llm.reply = "[PAN_1]"
    assert chat(("user", "hello")).json()["choices"][0]["message"]["content"] == "[PAN_1]"


@pytest.fixture
def server_log(caplog):
    """Everything the server writes to its log during one test."""
    caplog.set_level(logging.DEBUG)
    return caplog


def test_when_masking_fails_the_llm_is_not_called_and_nothing_leaks(llm, monkeypatch, server_log):
    def broken_mask(texts):
        raise RuntimeError(f"cannot handle {texts}")

    monkeypatch.setattr(main, "mask", broken_mask)
    response = chat(("user", "mera pan ABCPK1234F hai"))
    assert response.status_code == 500
    assert response.json() == {"detail": "Something went wrong in DPDP Shield"}
    assert llm.received == []
    # The log says what kind of error it was and where, but not its text.
    assert "Unexpected RuntimeError" in server_log.text
    assert "in broken_mask" in server_log.text
    assert "ABCPK1234F" not in server_log.text


def test_llm_failure_is_explained(llm, server_log):
    llm.status = 429
    response = chat(("user", "mera pan ABCPK1234F hai"))
    assert response.status_code == 502
    assert response.json() == {"detail": "The LLM answered with status 429"}
    assert "The LLM answered with status 429" in server_log.text
    assert "mera pan" not in server_log.text


def test_wrong_form_is_explained_without_repeating_the_content(llm, server_log):
    body = {"messages": [{"role": "ABCPK1234F", "content": "call 9876543210"}], "stream": True}
    response = client.post("/v1/chat/completions", json=body)
    assert response.json() == {
        "detail": [
            {
                "loc": ["body", "messages", 0, "role"],
                "msg": "Input should be 'system', 'user' or 'assistant'",
            },
            {"loc": ["body", "stream"], "msg": "Input should be False"},
        ]
    }
    missing_role = {"messages": [{"content": "call 9876543210"}]}
    assert "9876543210" not in client.post("/v1/chat/completions", json=missing_role).text
    assert "ABCPK1234F" not in server_log.text
    assert "9876543210" not in server_log.text


def test_every_request_is_logged_without_its_full_address(llm, server_log):
    messages = [{"role": "user", "content": "hello"}]
    client.post("/v1/chat/completions?pan=ABCPK1234F", json={"messages": messages})
    client.get("/ABCPK1234F")
    ours = [record.getMessage() for record in server_log.records if record.name == "uvicorn.error"]
    assert ours == ["/v1/chat/completions -> 200", "other address -> 404"]
    # Uvicorn's own request log would show the full address.
    assert logging.getLogger("uvicorn.access").disabled


@pytest.mark.parametrize(
    "body",
    [
        {},
        {"messages": []},
        {"messages": "hello"},
        {"messages": [{"role": "user"}]},
        {"messages": [{"role": "robot", "content": "hello"}]},
        {"messages": [{"role": "user", "content": None}]},
        {"messages": [{"role": "user", "content": [{"type": "text", "text": "hello"}]}]},
    ],
)
def test_wrong_form_is_refused_without_calling_the_llm(llm, body):
    assert client.post("/v1/chat/completions", json=body).status_code == 422
    assert llm.received == []


@pytest.mark.parametrize(
    "extra",
    [
        {"stream": True},
        {"tools": []},
        {"temperature": 0.5},
        {"user": "ABCPK1234F"},
        {"metadata": {"pan": "ABCPK1234F"}},
    ],
)
def test_unknown_field_is_refused_without_calling_the_llm(llm, extra):
    body = {"messages": [{"role": "user", "content": "hello"}]} | extra
    assert client.post("/v1/chat/completions", json=body).status_code == 422
    assert llm.received == []


def test_unknown_field_in_a_message_is_refused(llm):
    message = {"role": "user", "content": "hello", "name": "ABCPK1234F"}
    response = client.post("/v1/chat/completions", json={"messages": [message]})
    assert response.status_code == 422
    assert llm.received == []


def test_model_name_and_no_streaming_are_accepted(llm):
    body = {"messages": [{"role": "user", "content": "hello"}], "model": "any", "stream": False}
    assert client.post("/v1/chat/completions", json=body).status_code == 200
    # Neither is passed on: our own settings choose the model.
    assert llm.received == [{"model": "fake-model", "messages": body["messages"]}]


@pytest.mark.parametrize("too_many_bytes, status", [(0, 200), (1, 413)])
def test_too_long_request_is_refused(llm, too_many_bytes, status):
    start, end = b'{"messages": [{"role": "user", "content": "', b'"}]}'
    letters = main.MAX_REQUEST_BYTES - len(start) - len(end) + too_many_bytes
    response = client.post(
        "/v1/chat/completions",
        content=start + b"a" * letters + end,
        headers={"Content-Type": "application/json"},
    )
    assert response.status_code == status
    assert len(llm.received) == (1 if status == 200 else 0)


def test_value_is_hidden_even_where_it_has_no_clue(llm):
    chat(("user", "mera account 12345678901 hai"), ("user", "12345678901 galat hai kya?"))
    sent = [message["content"] for message in llm.received[0]["messages"]]
    assert sent == ["mera account [ACCOUNT_1] hai", "[ACCOUNT_1] galat hai kya?"]


def test_no_practice_value_reaches_the_llm(llm):
    # Never use the exam here.
    for message in load_messages("eval/messages_dev.jsonl"):
        chat(("user", message["text"]))
        sent = llm.received[-1]["messages"][0]["content"]
        for answer in message["answers"]:
            assert answer["value"] not in sent, message["id"]
