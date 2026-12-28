# Phase 3: The proxy

**Goal:** an app sends its messages to our server, the server masks them, asks the LLM, and returns the reply with the real values.

**Status:** in progress. This page becomes a full guide when the phase ends.

- [x] 3.1 LLM client
- [x] 3.2 `POST /v1/chat/completions`
- [x] 3.3 API key check
- [x] 3.4 Refuse anything we can't mask safely
- [x] 3.5 Clear errors, with no PII in server logs
- [x] 3.6 One real LLM call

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
        choice = response.json()["choices"][0]
        text = choice["message"]["content"]
        finish_reason = choice.get("finish_reason")
    except (ValueError, KeyError, IndexError, TypeError):
        raise LLMError("The LLM's reply had an unexpected form") from None
    if not isinstance(text, str):
        raise LLMError("The LLM's reply had no text")
    return text, finish_reason
```

- Every problem becomes one kind of error, `LLMError`. The rest of the app only has to handle that.
- A timeout is also a `RequestError`, so it must be checked first.
- `from None` leaves out the original error. It can hold the LLM's full reply, and errors often end up in logs.
- `["choices"][0]["message"]["content"]` is where OpenAI's format puts the text.
- `finish_reason` says why the LLM stopped: `"stop"` means it was finished, and `"length"` means the reply was cut off. `.get` gives `None` if the LLM didn't send one.

## `shield/main.py` (3.2 to 3.4)

**What it does:** connects all the parts. One request goes through these steps:

```
app  -->  check the size  -->  check the key  -->  check the form  -->  mask()  -->  ask_llm()  -->  restore()  -->  app
```

### The API key (3.3)

```python
bearer = HTTPBearer()


def check_api_key(sent: Annotated[HTTPAuthorizationCredentials, Depends(bearer)]):
    real_key = settings.shield_api_key.get_secret_value()
    if not secrets.compare_digest(sent.credentials.encode(), real_key.encode()):
        raise HTTPException(401, "Wrong API key", headers={"WWW-Authenticate": "Bearer"})
```

- An app sends the key in a header: `Authorization: Bearer <key>`. A header is extra information that travels with a request.
- `HTTPBearer` reads that header. If it is missing, it answers 401 itself.
- `Depends` tells FastAPI to run something first and hand us the result. FastAPI calls this a dependency.
- `secrets.compare_digest` takes the same time wherever the mistake is. With `==`, a wrong first letter is noticed a tiny bit sooner than a wrong last letter, and an attacker could measure that. This is called a timing attack.
- `.encode()` turns text into bytes, because `compare_digest` crashes on text with letters such as é.

```python
@app.post("/v1/chat/completions", dependencies=[Depends(check_api_key)])
```

This line protects the address. If `check_api_key` raises an error, `chat_completions` never runs.

### The form of a request

```python
class Message(BaseModel):
    model_config = ConfigDict(extra="forbid")

    role: Literal["system", "user", "assistant"]
    content: str


class ChatRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    messages: list[Message] = Field(min_length=1)
    model: str | None = None
    stream: Literal[False] | None = None
```

- `BaseModel` comes from Pydantic. FastAPI compares each request with it, and answers 422 ("I can't use this") if it doesn't fit.
- `Literal` allows only the listed words. `system` holds the app's instructions, `user` is the person, and `assistant` is an earlier reply of the LLM.
- `min_length=1` refuses an empty list.
- `extra="forbid"` (3.4) refuses fields we didn't list. Without it, Pydantic ignores them silently.
- `model` is accepted but not used, and `stream` may only be `false`.

### The size limit (3.4)

```python
app = FastAPI(title="DPDP Shield", max_body_size=MAX_REQUEST_BYTES)
```

FastAPI stops reading after 100,000 bytes and answers 413.

### `chat_completions(request)`

```python
    masked_texts, values = mask([message.content for message in request.messages])
    masked_messages = [
        {"role": message.role, "content": text}
        for message, text in zip(request.messages, masked_texts, strict=True)
    ]

    text, finish_reason = ask_llm(llm, settings.llm_model, masked_messages)
```

- All messages are masked together, so the same PAN gets the same label in each.
- `zip` walks through two lists side by side. `strict=True` gives an error if one is longer, so a message can never go missing unnoticed.
- We build the list for the LLM from scratch, with only the role and the masked text. Nothing else from the request can slip through.
- `values` exists only inside this function. When the request ends, it is gone. That is also why two users can't get each other's values.

The answer has the same form as OpenAI's own, so an existing app only needs to change its address.

### Errors and logs (3.5)

```python
@app.middleware("http")
async def log_safely(request, call_next):
    try:
        response = await call_next(request)
    except Exception as error:
        code = "".join(traceback.format_tb(error.__traceback__, limit=-10))
        log.error("Unexpected %s\n%s", type(error).__name__, code)
        response = JSONResponse({"detail": "Something went wrong in DPDP Shield"}, 500)
    route = request.scope.get("route")
    log.info("%s -> %s", route.path if route else "other address", response.status_code)
    return response
```

- Middleware is code that runs around every request. `call_next` handles the request, and we get control back afterwards.
- `except Exception` catches every crash we didn't expect. Without it, Uvicorn would log the error with its text, which can quote a message.
- `type(error).__name__` is only the kind of error, such as `ValueError`.
- `format_tb` gives the lines of code that led to the crash. They are our own code, never the values in it. `limit=-10` keeps the last 10.
- `async` and `await` let the server handle other requests while this one waits.

```python
@app.exception_handler(LLMError)
def llm_failed(request, error):
    log.warning("%s", error)
    return JSONResponse({"detail": str(error)}, 502)
```

- An exception handler says what to answer when one kind of error happens. The text of an `LLMError` is always our own, so it is safe to show and log.
- `wrong_form` does the same for requests with the wrong form. It keeps only the place (`loc`) and the explanation (`msg`), and drops `input`, which is the content that was sent.

## Two leaks closed (3.4)

### `find_everywhere(texts)` in `shield/masking.py`

An account number is only recognised with a clue such as "account" close by. So we now work in two rounds:

1. Search every message as before, and remember each value we find.
2. Search all messages again for exactly those values, with or without a clue.

```python
    known = {
        plain(match["value"]).translate(TO_CORE): match["type"]
        for matches in found
        for match in matches
    }
```

- `TO_CORE` turns a value into its core: small letters, without spaces, dashes or dots. So `1234-5678 901` and `12345678901` count as the same number.
- `find_repeats` looks for these cores. The list `positions` remembers where each character was in the real text, so we hide the right place.
- `settle_overlaps` from Phase 2 then makes sure that no two matches share a character.

### `plain(text)` in `shield/detectors.py`

```python
def plain(text):
    return text.translate(PLAIN)
```

- `translate` swaps single characters, using a table. Ours turns odd spaces and dashes into plain ones.
- One character always becomes one character, so every position stays the same.
- We only use the plain text for searching. The value itself comes from the original text, so restoring gives it back exactly.

## The first real call (3.6)

No code changed. We only put a real address, key and model name into `.env`:

| Setting | Value |
|---|---|
| `LLM_BASE_URL` | `https://api.groq.com/openai/v1` |
| `LLM_MODEL` | `openai/gpt-oss-120b` |

This is what one message looked like on its way:

```
user wrote:     mera account 12345678901 hai, IFSC SBIN0123456
Groq received:  mera account [ACCOUNT_1] hai, IFSC [IFSC_1]
Groq replied:   Mere account **[ACCOUNT_1]** (IFSC **[IFSC_1]**) mein ...
user saw:       Mere account **12345678901** (IFSC **SBIN0123456**) mein ...
```

## New terms

- **Client:** code that sends requests to a server.
- **Base URL:** the first part of an address, which all requests share.
- **Timeout:** how long we wait before giving up.
- **Status code:** the number a server answers with. 200 means OK, 401 a wrong key, 429 too many requests, and 500 a problem on their side.
- **Mock (pretend LLM):** a stand-in used in tests, so that no real request is sent.
- **401:** the status code for "I don't know you": the key is missing or wrong.
- **Dependency:** something FastAPI runs before our function, such as the key check.
- **Timing attack:** learning a secret by measuring how long a check takes.
- **Endpoint:** one address of a server, such as `POST /v1/chat/completions`.
- **Fixture:** a function that prepares something for a test, such as the pretend LLM.
- **End-to-end test:** a test of the whole path, from the app to the LLM and back.
- **413:** the status code for "your request is too big".
- **422:** the status code for "I understand the request, but it doesn't have the right form".
- **Non-breaking space:** a space that looks normal but is a different character. Websites use it to keep a number on one line.
- **Log:** the lines a server writes about what it is doing.
- **Middleware:** code that runs around every request.
- **Exception handler:** a function that turns one kind of error into an answer.
- **Traceback:** the list of code lines that led to an error.
- **500 and 502:** 500 means "I crashed", and 502 means "the server I depend on failed".
