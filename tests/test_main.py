"""Checks the web addresses by sending requests to the app, without a real server."""

import json

import httpx2
import pytest
from fastapi.testclient import TestClient

from eval.fill_values import load_messages
from shield import main
from shield.llm_client import make_client

client = TestClient(main.app)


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


def test_health_says_ok():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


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


def test_no_practice_value_reaches_the_llm(llm):
    # Never use the exam here.
    for message in load_messages("eval/messages_dev.jsonl"):
        chat(("user", message["text"]))
        sent = llm.received[-1]["messages"][0]["content"]
        for answer in message["answers"]:
            assert answer["value"] not in sent, message["id"]
