"""Checks the LLM client with a pretend LLM. No real request is sent."""

import json
import traceback

import httpx2
import pytest

from shield.config import Settings
from shield.llm_client import LLMError, ask_llm, make_client

MESSAGES = [{"role": "user", "content": "mera pan [PAN_1] hai"}]


def ask(pretend_llm):
    """Asks a pretend LLM: a function that gets the request and returns the response."""
    client = make_client(Settings(_env_file=None), transport=httpx2.MockTransport(pretend_llm))
    return ask_llm(client, "fake-model", MESSAGES)


def reply_with(text):
    choice = {"message": {"content": text}, "finish_reason": "stop"}
    return httpx2.Response(200, json={"choices": [choice]})


def test_sends_the_right_request_and_returns_the_reply():
    requests = []

    def pretend_llm(request):
        requests.append(request)
        return reply_with("[PAN_1] mil gaya")

    assert ask(pretend_llm) == ("[PAN_1] mil gaya", "stop")
    [request] = requests  # exactly one request
    assert request.method == "POST"
    assert str(request.url) == "https://llm.example.com/v1/chat/completions"
    assert request.headers["Authorization"] == "Bearer fake-llm-key"
    assert json.loads(request.content) == {"model": "fake-model", "messages": MESSAGES}


def test_maximum_length_is_sent_only_if_we_have_one():
    bodies = []

    def pretend_llm(request):
        bodies.append(json.loads(request.content))
        return reply_with("ok")

    client = make_client(Settings(_env_file=None), transport=httpx2.MockTransport(pretend_llm))
    ask_llm(client, "fake-model", MESSAGES, max_tokens=500)
    ask_llm(client, "fake-model", MESSAGES)
    assert bodies[0]["max_completion_tokens"] == 500
    assert "max_completion_tokens" not in bodies[1]


def test_address_may_end_with_a_slash(monkeypatch):
    monkeypatch.setenv("LLM_BASE_URL", "https://llm.example.com/v1beta/openai/")
    urls = []

    def pretend_llm(request):
        urls.append(str(request.url))
        return reply_with("ok")

    ask(pretend_llm)
    assert urls == ["https://llm.example.com/v1beta/openai/chat/completions"]


def test_missing_finish_reason_is_none():
    body = {"choices": [{"message": {"content": "ok"}}]}
    assert ask(lambda request: httpx2.Response(200, json=body)) == ("ok", None)


@pytest.mark.parametrize("status", [302, 400, 401, 404, 429, 500])
def test_error_status_is_reported_without_the_llms_words(status):
    def pretend_llm(request):
        # Some providers repeat the message in their error reply.
        return httpx2.Response(status, text="Bad message: mera pan [PAN_1] hai")

    with pytest.raises(LLMError) as error:
        ask(pretend_llm)
    assert str(error.value) == f"The LLM answered with status {status}"


@pytest.mark.parametrize(
    "problem, expected",
    [
        (httpx2.ReadTimeout("secret"), "The LLM took too long to answer"),
        (httpx2.ConnectTimeout("secret"), "The LLM took too long to answer"),
        (httpx2.ConnectError("secret"), "Could not reach the LLM"),
    ],
)
def test_connection_problems_are_reported(problem, expected):
    def pretend_llm(request):
        raise problem

    with pytest.raises(LLMError) as error:
        ask(pretend_llm)
    assert str(error.value) == expected
    # This is what a server would write to its log.
    assert "secret" not in "".join(traceback.format_exception(error.value))


@pytest.mark.parametrize(
    "body",
    [
        "secret, not JSON",
        "[]",
        "null",
        "{}",
        '{"choices": []}',
        '{"choices": [{"message": {}}]}',
        '{"choices": [{"message": {"content": null}}]}',
        '{"choices": [{"message": {"content": ["secret"]}}]}',
    ],
)
def test_strange_replies_are_refused(body):
    with pytest.raises(LLMError) as error:
        ask(lambda request: httpx2.Response(200, text=body))
    assert "secret" not in "".join(traceback.format_exception(error.value))
    # The original error holds the whole reply, so logs must not show it.
    assert error.value.__context__ is None or error.value.__suppress_context__
