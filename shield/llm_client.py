"""Sends masked messages to the LLM and returns its reply.

Only masked text may reach this file. It doesn't mask anything itself.
"""

import httpx2


class LLMError(Exception):
    """The LLM gave no usable reply.

    The text says what went wrong, but never what was in the messages. Providers sometimes
    repeat the message in their error replies, so we never copy their words either.
    """


def make_client(settings, transport=None):
    """Creates the connection to the LLM. We make one and use it for every call.

    Tests pass their own "transport", which is the part that really sends the request.
    """
    return httpx2.Client(
        base_url=str(settings.llm_base_url),
        headers={"Authorization": f"Bearer {settings.llm_api_key.get_secret_value()}"},
        # An LLM can need a while to write its reply, but it shouldn't take long to connect.
        timeout=httpx2.Timeout(60, connect=10),
        transport=transport,
    )


def ask_llm(client, model, messages, max_tokens=None):
    """Sends the messages. Returns the text of the reply, and why the LLM stopped.

    messages: [{"role": "user", "content": "..."}], already masked.
    The reason is usually "stop" (it was finished) or "length" (the reply was cut off).
    """
    body = {"model": model, "messages": messages}
    if max_tokens is not None:
        body["max_completion_tokens"] = max_tokens

    # "from None" leaves out the original error, which may hold parts of the reply.
    try:
        response = client.post("chat/completions", json=body)
    except httpx2.TimeoutException:
        raise LLMError("The LLM took too long to answer") from None
    except httpx2.RequestError:
        raise LLMError("Could not reach the LLM") from None

    if response.status_code != 200:
        raise LLMError(f"The LLM answered with status {response.status_code}")

    try:
        choice = response.json()["choices"][0]
        text = choice["message"]["content"]
        finish_reason = choice.get("finish_reason")
    except (ValueError, KeyError, IndexError, TypeError):
        raise LLMError("The LLM's reply had an unexpected form") from None
    # For example, content is empty (null) when the LLM wants to call a tool.
    if not isinstance(text, str):
        raise LLMError("The LLM's reply had no text")
    return text, finish_reason
