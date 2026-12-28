"""The web app. Start it with: uv run uvicorn shield.main:app --reload"""

import logging
import secrets
import time
import traceback
import uuid
from contextlib import asynccontextmanager
from typing import Annotated, Literal

import psycopg
from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import AfterValidator, BaseModel, ConfigDict, Field

from shield.call_log import finish_call, log_call
from shield.config import Settings
from shield.consent import give_consent, has_consent, withdraw_consent
from shield.database import create_tables, make_pool
from shield.detectors import find_pii
from shield.erasure import erase_user
from shield.llm_client import LLMError, ask_llm, make_client
from shield.masking import mask, restore

# Read the settings first, so a missing key stops the app at startup
# instead of causing a confusing error on the first request.
settings = Settings()

# Checking a very long message for PII takes seconds, so we refuse requests over
# 100,000 bytes with status 413. A plain English letter is 1 byte, a Hindi one is 3.
MAX_REQUEST_BYTES = 100_000

pool = make_pool(settings)


@asynccontextmanager
async def lifespan(app):
    """Runs once: the part before "yield" at startup, the rest when the app stops."""
    # If Postgres can't be reached, this fails and the app doesn't start.
    pool.open()
    try:
        create_tables(pool)
        yield
    finally:
        pool.close()


app = FastAPI(title="DPDP Shield", max_body_size=MAX_REQUEST_BYTES, lifespan=lifespan)

llm = make_client(settings)

# Uvicorn, our web server, prints what we write to this log.
log = logging.getLogger("uvicorn.error")
# Its own request log contains the full address, and someone may put PII there, as in
# "?pan=...". So we switch it off and write our own line in log_safely.
logging.getLogger("uvicorn.access").disabled = True


@app.middleware("http")
async def log_safely(request, call_next):
    """Runs around every request. Nothing from the request itself goes into the log."""
    try:
        response = await call_next(request)
    except Exception as error:
        # The error's own text may quote a message, so we log only its kind and the last
        # lines of code that ran.
        code = "".join(traceback.format_tb(error.__traceback__, limit=-10))
        log.error("Unexpected %s\n%s", type(error).__name__, code)
        response = JSONResponse({"detail": "Something went wrong in DPDP Shield"}, 500)
    # FastAPI fills in "route" when the address is one of ours.
    route = request.scope.get("route")
    log.info("%s -> %s", route.path if route else "other address", response.status_code)
    return response


@app.exception_handler(LLMError)
def llm_failed(request, error):
    """Tells the app why there is no reply. An LLMError never contains message text."""
    log.warning("%s", error)
    return JSONResponse({"detail": str(error)}, 502)


@app.exception_handler(psycopg.OperationalError)
def database_failed(request, error):
    """Answers when Postgres is down or too slow. The error's text may hold values."""
    log.error("The database failed: %s", type(error).__name__)
    return JSONResponse({"detail": "The database is not available"}, 503)


@app.exception_handler(RequestValidationError)
def wrong_form(request, error):
    """Says what is wrong and where, but doesn't repeat what was sent.

    Apps often log the errors they get, and FastAPI's own answer would quote the message.
    """
    problems = [{"loc": problem["loc"], "msg": problem["msg"]} for problem in error.errors()]
    return JSONResponse({"detail": problems}, 422)


# Reads the key from the header "Authorization: Bearer <key>", which is how OpenAI's
# library sends it. Without that header, HTTPBearer itself answers 401.
bearer = HTTPBearer()


def check_api_key(sent: Annotated[HTTPAuthorizationCredentials, Depends(bearer)]):
    """Stops the request with 401 unless it carries our SHIELD_API_KEY."""
    real_key = settings.shield_api_key.get_secret_value()
    # "==" stops at the first wrong letter, so its speed gives away how much was right.
    # compare_digest takes the same time wherever the mistake is. It needs bytes,
    # because it can't compare text with letters such as é.
    if not secrets.compare_digest(sent.credentials.encode(), real_key.encode()):
        raise HTTPException(401, "Wrong API key", headers={"WWW-Authenticate": "Bearer"})


def refuse_pii(user_id):
    """Stops an app from using a phone number, PAN or Aadhaar as the user ID.

    We save the ID, so it must not be personal data itself. A random ID can contain
    something that looks like PII by chance, so we only refuse if it is more than half.
    UUIDs, a common kind of random ID, have at least 32 characters and are always fine.
    """
    for match in find_pii(user_id) if len(user_id) < 32 else []:
        length = match["end"] - match["start"]
        if match["type"] in ("PHONE", "PAN", "AADHAAR") and length > len(user_id) / 2:
            raise ValueError("The user ID looks like personal data. Use a random ID instead")
    return user_id


# The two headers that say who the request is about, and why. An email doesn't fit the
# pattern of the ID. A purpose has no digits, so nobody can put a number there.
UserId = Annotated[
    str, Header(alias="X-User-Id", pattern="^[A-Za-z0-9_-]{1,64}$"), AfterValidator(refuse_pii)
]
Purpose = Annotated[str, Header(alias="X-Purpose", pattern="^[a-z_]{1,50}$")]


class Message(BaseModel):
    # An unknown field could hold PII, or ask for something we don't do, so we refuse it.
    model_config = ConfigDict(extra="forbid")

    role: Literal["system", "user", "assistant"]
    content: str


class ChatRequest(BaseModel):
    """What an app sends us. FastAPI refuses a request that doesn't fit this form."""

    model_config = ConfigDict(extra="forbid")

    messages: list[Message] = Field(min_length=1)
    # OpenAI's library always sends a model name. We accept it, but use our own setting.
    model: str | None = None
    # Some apps say "no streaming" themselves. That is fine, because we don't stream.
    stream: Literal[False] | None = None


@app.get("/health")
def health():
    """Says the app is running. Monitoring tools call this every few seconds."""
    return {"status": "ok"}


@app.get("/ready")
def ready():
    """Says whether the app can do its work, which needs the database."""
    with pool.connection() as connection:
        connection.execute("SELECT 1")
    return {"status": "ready"}


@app.post("/consents", dependencies=[Depends(check_api_key)])
def give(user_id: UserId, purpose: Purpose):
    """The app tells us that this user agreed to this purpose."""
    with pool.connection() as connection:
        give_consent(connection, user_id, purpose)
    return {"purpose": purpose, "consent": True}


@app.delete("/consents", dependencies=[Depends(check_api_key)])
def withdraw(user_id: UserId, purpose: Purpose):
    """The app tells us that this user no longer agrees to this purpose."""
    with pool.connection() as connection:
        withdraw_consent(connection, user_id, purpose)
    return {"purpose": purpose, "consent": False}


@app.delete("/users", dependencies=[Depends(check_api_key)])
def erase(user_id: UserId):
    """Removes everything we store about this user, and returns a receipt."""
    # The receipt leaves this function after "with", so only once the deletion is final.
    with pool.connection() as connection:
        receipt = erase_user(connection, user_id)
    return receipt


NO_CONSENT = "This user has not agreed to this purpose"


def check_consent(connection, user_id, purpose):
    """Says whether the user agrees to this purpose. If not, records the refusal."""
    allowed = has_consent(connection, user_id, purpose)
    if not allowed:
        log_call(connection, user_id, purpose, "no_consent")
    return allowed


def note_end(call_id, status):
    """Notes how a call ended. The LLM has already answered, so a problem here is only
    logged. The user still gets the reply, and the row stays "started"."""
    try:
        with pool.connection() as connection:
            finish_call(connection, call_id, status)
    except psycopg.OperationalError as error:
        log.error("Could not note the end of a call: %s", type(error).__name__)


@app.post("/v1/chat/completions", dependencies=[Depends(check_api_key)])
def chat_completions(request: ChatRequest, user_id: UserId, purpose: Purpose):
    """Checks consent, masks the messages, asks the LLM, and puts the real values back."""
    # If the database fails here, the error stops us before the LLM is called.
    with pool.connection() as connection:
        allowed = check_consent(connection, user_id, purpose)
    # Not inside "with": an error in there would undo the row we just saved.
    if not allowed:
        raise HTTPException(403, NO_CONSENT)

    # "values" holds real PII. It lives only in this function, so it is gone when the
    # request ends. If masking fails, the error stops us here, before the LLM is called.
    masked_texts, values = mask([message.content for message in request.messages])
    masked_messages = [
        {"role": message.role, "content": text}
        for message, text in zip(request.messages, masked_texts, strict=True)
    ]

    # Saved before the call. If saving fails, nothing is sent, so no call goes unrecorded.
    # We ask for consent again, because the user may have been erased during the masking.
    with pool.connection() as connection:
        allowed = check_consent(connection, user_id, purpose)
        if allowed:
            call_id = log_call(connection, user_id, purpose, "started", values)
    if not allowed:
        raise HTTPException(403, NO_CONSENT)

    try:
        text, finish_reason = ask_llm(
            llm, settings.llm_model, masked_messages, settings.llm_max_tokens
        )
    except LLMError:
        note_end(call_id, "llm_failed")
        raise
    note_end(call_id, "answered")

    # The same form as OpenAI's own answer, so existing apps can read it.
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
