# Phase 3: The proxy

**Goal:** an app sends its messages to our server, the server masks them, asks the LLM, and returns the reply with the real values.

**Status:** in progress. This page becomes a full guide when the phase ends.

- [x] 3.1 LLM client
- [ ] 3.2 `POST /v1/chat/completions`
- [ ] 3.3 API key check
- [ ] 3.4 Refuse anything we can't mask safely
- [ ] 3.5 Clear errors, with no PII in server logs
- [ ] 3.6 One real LLM call

## Settings (3.1)

`shield/config.py` has three new settings. The app doesn't start without them.

| Setting | Meaning |
|---|---|
| `LLM_BASE_URL` | The provider's address, up to the part before `/chat/completions` |
| `LLM_API_KEY` | The key we got from the provider |
| `LLM_MODEL` | The exact name of the model |

```python
    @field_validator("llm_base_url")
    @classmethod
    def must_be_encrypted(cls, url):
        if url.scheme != "https" and url.host not in ("localhost", "127.0.0.1"):
            raise ValueError("LLM_BASE_URL must start with https://")
        return url
```

- `@field_validator` runs our own check after Pydantic has read the value.
- `url.scheme` is the part before `://`, and `url.host` is the name of the computer.
- `localhost` and `127.0.0.1` both mean "this computer".

## `shield/llm_client.py` (3.1)

**What it does:** sends masked messages to the LLM and returns the text of its reply.

### `make_client(settings)`

```python
    return httpx2.Client(
        base_url=str(settings.llm_base_url),
        headers={"Authorization": f"Bearer {settings.llm_api_key.get_secret_value()}"},
        timeout=httpx2.Timeout(60, connect=10),
        transport=transport,
    )
```

- A client keeps the connection open between calls, which saves time.
- `Authorization: Bearer ...` is the usual way to send a key.
- `get_secret_value()` is needed because `SecretStr` hides the key everywhere else.
- `timeout`: 10 seconds to connect, and 60 seconds of silence before we give up.
- `transport` is the part that really sends the request. Tests put a pretend LLM there.

### `ask_llm(client, model, messages)`

```python
    try:
        response = client.post("chat/completions", json={"model": model, "messages": messages})
    except httpx2.TimeoutException:
        raise LLMError("The LLM took too long to answer") from None
    except httpx2.RequestError:
        raise LLMError("Could not reach the LLM") from None

    if response.status_code != 200:
        raise LLMError(f"The LLM answered with status {response.status_code}")

    try:
        text = response.json()["choices"][0]["message"]["content"]
    except (ValueError, KeyError, IndexError, TypeError):
        raise LLMError("The LLM's reply had an unexpected form") from None
    if not isinstance(text, str):
        raise LLMError("The LLM's reply had no text")
    return text
```

- Every problem becomes one kind of error, `LLMError`. The rest of the app only has to handle that.
- A timeout is also a `RequestError`, so it must be checked first.
- `from None` leaves out the original error. It can hold the LLM's full reply, and errors often end up in logs.
- `["choices"][0]["message"]["content"]` is where OpenAI's format puts the text.

## New terms

- **Client:** code that sends requests to a server.
- **Base URL:** the first part of an address, which all requests share.
- **Timeout:** how long we wait before giving up.
- **Status code:** the number a server answers with. 200 means OK, 401 a wrong key, 429 too many requests, and 500 a problem on their side.
- **Mock (pretend LLM):** a stand-in used in tests, so that no real request is sent.
