# Phase 3: The proxy

Finished on 2026-12-28. The code below is shown as it was at the end of this phase, with its comments left out. Later phases may change it.

## What we achieved

**Goal:** an app sends its messages to our server, the server masks them, asks the LLM, and returns the reply with the real values.

- A working proxy. An app that uses OpenAI's library only changes its address and key.
- Only apps with our API key get in.
- Requests we can't handle safely are refused with a clear reason.
- When something breaks, the app learns why, and no message text gets into the server log.
- Two masking leaks found and closed.
- First calls to a real LLM (Groq). None of the 8 recorded messages contained a real value.
- 456 automated tests, all passing.

**Not built yet:**

- Consent, the purpose log and erasure don't exist. The server doesn't ask whose data it is.
- Streaming and options such as `temperature` or `max_tokens` are refused.
- All apps share one key, and nothing limits how many requests an app may send.
- Names, addresses and dates of birth are not masked. `docs/TESTING.md` lists the known limits under 2.9 and 3.4.
- We haven't measured how often a real LLM copies a label wrongly.

| Subtask | Result |
|---|---|
| 3.1 | LLM client and its settings |
| 3.2 | `POST /v1/chat/completions` |
| 3.3 | API key check |
| 3.4 | Unknown fields and big requests refused, two leaks closed |
| 3.5 | Clear errors, no PII in the server log |
| 3.6 | First real calls |

## How the files work together

```
app  -->  main.py  -->  masking.py: mask()  -->  llm_client.py  -->  LLM
             ^              |                                         |
             |        detectors.py, checksum.py                       |
             |                                                        v
app  <--  main.py  <--  masking.py: restore()  <----------------  its reply
```

One request goes through these steps. If one fails, the later ones don't run:

| Step | Where | If it fails |
|---|---|---|
| 1. Is it small enough? | `main.py`, `max_body_size` | 413 |
| 2. Is the key right? | `main.py`, `check_api_key` | 401 |
| 3. Does it have the right form? | `main.py`, `ChatRequest` | 422 |
| 4. Mask all messages | `masking.py`, `mask` | 500 |
| 5. Ask the LLM | `llm_client.py`, `ask_llm` | 502 |
| 6. Put the real values back | `masking.py`, `restore` | 500 |

---

## `shield/config.py` (3.1)

**What it does:** reads the settings from `.env`. Three are new, and the app doesn't start without them.

| Setting | Meaning | We used |
|---|---|---|
| `LLM_BASE_URL` | The provider's address, up to the part before `/chat/completions` | `https://api.groq.com/openai/v1` |
| `LLM_API_KEY` | The key we got from the provider | Secret, only in `.env` |
| `LLM_MODEL` | The exact name of the model | `openai/gpt-oss-120b` |

**Why settings:** many providers accept OpenAI's message format. Changing the provider means changing `.env`, not the code.

```python
class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        hide_input_in_errors=True,
    )

    shield_api_key: SecretStr = Field(min_length=32)

    llm_base_url: HttpUrl
    llm_api_key: SecretStr = Field(min_length=1)
    llm_model: str = Field(min_length=1)

    @field_validator("llm_base_url")
    @classmethod
    def must_be_encrypted(cls, url):
        if url.scheme != "https" and url.host not in ("localhost", "127.0.0.1"):
            raise ValueError("LLM_BASE_URL must start with https://")
        return url
```

- `HttpUrl` accepts only a real web address, and `min_length=1` refuses an empty value.
- `@field_validator` runs our own check after Pydantic has read the value.
- `url.scheme` is the part before `://`, and `url.host` is the name of the computer. `localhost` and `127.0.0.1` both mean "this computer".
- **Why https:** with `http`, anyone on the way could read the messages and our key.

---

## `shield/llm_client.py` (3.1)

**What it does:** sends masked messages to the LLM and returns its reply. It is the only file that sends anything out.

### `make_client(settings)`

```python
def make_client(settings, transport=None):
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
def ask_llm(client, model, messages):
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
- We never copy the LLM's own words into an error, because some providers quote the message.
- `["choices"][0]["message"]["content"]` is where OpenAI's format puts the text.
- `finish_reason` says why the LLM stopped: `"stop"` means it was finished, and `"length"` means the reply was cut off. `.get` gives `None` if the LLM didn't send one.

---

## `shield/main.py` (3.2 to 3.5)

**What it does:** connects all the parts and answers the app.

### The start of the file

```python
settings = Settings()
MAX_REQUEST_BYTES = 100_000
app = FastAPI(title="DPDP Shield", max_body_size=MAX_REQUEST_BYTES)
llm = make_client(settings)
log = logging.getLogger("uvicorn.error")
```

- `max_body_size` makes FastAPI stop reading after 100,000 bytes and answer 413. **Why:** the most awkward request of that size took 2.13 seconds to check.
- We make one `llm` client and use it for every request.
- `log` is where Uvicorn, our web server, prints its lines. One more line in the file switches off Uvicorn's own request log, because it shows the full web address, and someone may put PII there.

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

### The form of a request (3.2 and 3.4)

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

- `BaseModel` comes from Pydantic. FastAPI compares each request with it, and answers 422 if it doesn't fit.
- `Literal` allows only the listed words. `system` holds the app's instructions, `user` is the person, and `assistant` is an earlier reply of the LLM.
- `extra="forbid"` refuses fields we didn't list. **Why:** a field such as `user` could hold PII, and without this line Pydantic ignores it silently.
- `min_length=1` refuses an empty list.
- `model` is accepted because OpenAI's library always sends it, but our own setting decides. `stream` may only be `false`.

### `chat_completions(request)` (3.2)

```python
@app.post("/v1/chat/completions", dependencies=[Depends(check_api_key)])
def chat_completions(request: ChatRequest):
    masked_texts, values = mask([message.content for message in request.messages])
    masked_messages = [
        {"role": message.role, "content": text}
        for message, text in zip(request.messages, masked_texts, strict=True)
    ]

    text, finish_reason = ask_llm(llm, settings.llm_model, masked_messages)

    return {
        "id": f"chatcmpl-{uuid.uuid4().hex}",
        "object": "chat.completion",
        "created": int(time.time()),
        "model": settings.llm_model,
        "choices": [
            {
                "index": 0,
                "message": {"role": "assistant", "content": restore(text, values)},
                "finish_reason": finish_reason,
            }
        ],
    }
```

- `dependencies=[Depends(check_api_key)]` protects the address. With a wrong key, this function never runs.
- All messages are masked together, so the same PAN gets the same label in each.
- `zip` walks through two lists side by side. `strict=True` gives an error if one is longer, so a message can never go missing unnoticed.
- We build the list for the LLM from scratch, with only the role and the masked text. Nothing else from the request can slip through.
- `values` exists only inside this function. When the request ends, it is gone. That is also why two users can't get each other's values.
- The answer has the same form as OpenAI's own, so OpenAI's library can read it.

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
- `format_tb` gives the lines of code that led to the crash, never the values in them. `limit=-10` keeps the last 10.
- `route` is filled in only for addresses we know, so an unknown address is never logged.
- `async` and `await` let the server handle other requests while this one waits.

```python
@app.exception_handler(LLMError)
def llm_failed(request, error):
    log.warning("%s", error)
    return JSONResponse({"detail": str(error)}, 502)


@app.exception_handler(RequestValidationError)
def wrong_form(request, error):
    problems = [{"loc": problem["loc"], "msg": problem["msg"]} for problem in error.errors()]
    return JSONResponse({"detail": problems}, 422)
```

- An exception handler says what to answer when one kind of error happens.
- The text of an `LLMError` is always our own, so it is safe to show and log.
- `wrong_form` keeps the place (`loc`) and the explanation (`msg`) of each problem. It drops `input`, which is the content that was sent.

---

## Two leaks closed (3.4)

### A repeated value without a clue: `shield/masking.py`

"mera account 12345678901 hai" was masked, because "account" is a clue. If the next message said "12345678901 galat hai", the LLM saw the number. So we now search in two rounds: first as before, then again for every value we found.

```python
GAPS = " -."
TO_CORE = str.maketrans(ascii_uppercase, ascii_lowercase, GAPS)


def find_everywhere(texts):
    found = [find_pii(text) for text in texts]
    known = {
        plain(match["value"]).translate(TO_CORE): match["type"]
        for matches in found
        for match in matches
    }

    result = []
    for text, matches in zip(texts, found, strict=True):
        places = [(match["type"], match["start"], match["end"]) for match in matches]
        result.append(settle_overlaps(text, places + find_repeats(text, known)))
    return result


def find_repeats(text, known):
    text = plain(text)
    core = text.translate(TO_CORE)
    positions = [i for i, character in enumerate(text) if character not in GAPS]
    places = []
    for value, pii_type in known.items():
        at = core.find(value)
        while at != -1:
            places.append((pii_type, positions[at], positions[at + len(value) - 1] + 1))
            at = core.find(value, at + 1)
    return places
```

- `TO_CORE` turns a value into its core: small letters, without spaces, dashes or dots. So `1234-5678 901` and `12345678901` count as the same number.
- `positions` remembers where each character of the core was in the real text, so we hide the right place.
- `core.find(value, at + 1)` goes on only one step, so matches that overlap are found too.
- `settle_overlaps` from Phase 2 then makes sure that no two matches share a character.

### Spaces that aren't spaces: `shield/detectors.py`

A number copied from a website can hold a non-breaking space. It looks normal, but our patterns didn't know it.

```python
ODD_DASHES = [*range(0x2010, 0x2016), 0x2212]
PLAIN = dict.fromkeys(ODD_SPACES, " ") | dict.fromkeys(ODD_DASHES, "-")


def plain(text):
    return text.translate(PLAIN)
```

- `ODD_SPACES`, not shown here, lists the odd spaces and invisible characters by their number in Unicode, the list of all characters. `0xA0` is the non-breaking space.
- `translate` swaps single characters, using the table `PLAIN`.
- One character always becomes one character, so every position stays the same.
- We only use the plain text for searching. The value itself comes from the original text, so restoring gives it back exactly.

---

## The first real calls (3.6)

No code changed. We only filled in `.env`. This is what one message looked like on its way:

```
user wrote:     mera account 12345678901 hai, IFSC SBIN0123456
Groq received:  mera account [ACCOUNT_1] hai, IFSC [IFSC_1]
user saw:       Mere account **12345678901** (IFSC **SBIN0123456**) mein ...
```

**What surprised us:** the model refused two messages that only asked it to repeat a PAN or an Aadhaar. When we told it that `[PAN_1]` is a placeholder, it answered both. We tried each only once, so this is a hint and not a measurement.

---

## The tests

### `tests/conftest.py` and `tests/test_config.py`

`conftest.py` sets made-up LLM settings. The address is `llm.example.com`, which is reserved for examples, so a test can never reach a real LLM. `test_config.py` checks that a missing setting or an `http` address stops the app.

### `tests/test_llm_client.py`

A pretend LLM (`httpx2.MockTransport`) gets our request and answers whatever we tell it. We check the request we send, and that error statuses, broken connections and strange replies all become an `LLMError` without the LLM's words.

### `tests/test_main.py`

- `PretendLLM` remembers every request. So a test can check what the LLM received, and that it received nothing when it shouldn't.
- `test_every_address_except_health_needs_a_key` goes through all our addresses, so a new one can't be left open by mistake.
- `test_no_practice_value_reaches_the_llm` sends all 75 practice messages through the server.
- `caplog` collects what the server writes to its log, so we can check that no PII is in it.

### `tests/test_masking.py` and `tests/test_detectors.py`

New cases for the two leaks: repeated values in another spacing, and nine kinds of odd spaces and dashes.

### Tests outside pytest

We also ran the real server with OpenAI's own library, sent 200 requests with 50 at a time, and caused 11 kinds of failure to read the log afterwards. The results are in `docs/TESTING.md`.

---

## Check yourself

Try answering these without looking. An interviewer might ask something similar.

1. A reply contains the user's real PAN. Does that mean the LLM saw it?
2. What happens to the message if `mask()` crashes, and why?
3. Why do we refuse unknown fields instead of ignoring them?
4. Why is `==` a bad way to compare a secret key?
5. What is the difference between 401, 422, 500 and 502?
6. Why does the log show the kind of an error, but not its text?
7. Two users send different PANs at the same moment. Why can't they get each other's?

## New terms

- **Proxy:** a server that stands between an app and another server.
- **Client:** code that sends requests to a server.
- **Endpoint:** one address of a server, such as `POST /v1/chat/completions`.
- **Base URL:** the first part of an address, which all requests share.
- **Header:** extra information that travels with a request, such as the key.
- **Timeout:** how long we wait before giving up.
- **Status code:** the number a server answers with. 200 means OK.
- **401:** the key is missing or wrong.
- **413:** the request is too big.
- **422:** the request doesn't have the right form.
- **429:** too many requests. An LLM provider may answer this.
- **500 and 502:** 500 means "I crashed", and 502 means "the server I depend on failed".
- **Dependency:** something FastAPI runs before our function, such as the key check.
- **Timing attack:** learning a secret by measuring how long a check takes.
- **Middleware:** code that runs around every request.
- **Exception handler:** a function that turns one kind of error into an answer.
- **Log:** the lines a server writes about what it is doing.
- **Traceback:** the list of code lines that led to an error.
- **Non-breaking space:** a space that looks normal but is a different character. Websites use it to keep a number on one line.
- **Mock (pretend LLM):** a stand-in used in tests, so that no real request is sent.
- **Fixture:** a function that prepares something for a test, such as the pretend LLM.
- **End-to-end test:** a test of the whole path, from the app to the LLM and back.
