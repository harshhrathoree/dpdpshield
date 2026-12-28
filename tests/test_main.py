"""Checks the web addresses by sending requests to the app, without a real server."""

import json

import httpx2
import pytest
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient

from eval.fill_values import load_messages
from shield import main
from shield.llm_client import make_client

KEY = "fake-key-for-tests-only-0123456789"  # the same as in conftest.py

client = TestClient(main.app, headers={"Authorization": f"Bearer {KEY}"})
stranger = TestClient(main.app)  # sends no key


class PretendLLM:
    """Remembers every request it gets, and always gives the same reply."""

    def __init__(self):
        self.received = []
        self.reply = "ok"
        self.finish_reason = "stop"

    def answer(self, request):
        self.received.append(json.loads(request.content))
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


def test_every_address_except_health_needs_a_key():
    # This also covers addresses we add later, in case someone forgets the check.
    routes = [route for route in main.app.routes if isinstance(route, APIRoute)]
    protected = [route for route in routes if route.path != "/health"]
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


def test_llm_is_not_called_when_masking_fails(llm, monkeypatch):
    def broken_mask(texts):
        raise RuntimeError("something went wrong")

    monkeypatch.setattr(main, "mask", broken_mask)
    with pytest.raises(RuntimeError):
        chat(("user", "mera pan ABCPK1234F hai"))
    assert llm.received == []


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
