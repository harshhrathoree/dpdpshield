"""The web app. Start it with: uv run uvicorn shield.main:app --reload"""

import secrets
import time
import uuid
from typing import Annotated, Literal

from fastapi import Depends, FastAPI, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, ConfigDict, Field

from shield.config import Settings
from shield.llm_client import ask_llm, make_client
from shield.masking import mask, restore

# Read the settings first, so a missing key stops the app at startup
# instead of causing a confusing error on the first request.
settings = Settings()

# Checking a very long message for PII takes seconds, so we refuse requests over
# 100,000 bytes with status 413. A plain English letter is 1 byte, a Hindi one is 3.
MAX_REQUEST_BYTES = 100_000

app = FastAPI(title="DPDP Shield", max_body_size=MAX_REQUEST_BYTES)

llm = make_client(settings)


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


@app.post("/v1/chat/completions", dependencies=[Depends(check_api_key)])
def chat_completions(request: ChatRequest):
    """Masks the messages, asks the LLM, and puts the real values back in its reply."""
    # "values" holds real PII. It lives only in this function, so it is gone when the
    # request ends. If masking fails, the error stops us here, before the LLM is called.
    masked_texts, values = mask([message.content for message in request.messages])
    masked_messages = [
        {"role": message.role, "content": text}
        for message, text in zip(request.messages, masked_texts, strict=True)
    ]

    text, finish_reason = ask_llm(llm, settings.llm_model, masked_messages)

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
