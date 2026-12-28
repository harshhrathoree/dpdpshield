"""The web app. Start it with: uv run uvicorn shield.main:app --reload"""

import time
import uuid
from typing import Literal

from fastapi import FastAPI
from pydantic import BaseModel, Field

from shield.config import Settings
from shield.llm_client import ask_llm, make_client
from shield.masking import mask, restore

# Read the settings first, so a missing key stops the app at startup
# instead of causing a confusing error on the first request.
settings = Settings()

app = FastAPI(title="DPDP Shield")

llm = make_client(settings)


class Message(BaseModel):
    role: Literal["system", "user", "assistant"]
    content: str


class ChatRequest(BaseModel):
    """What an app sends us. FastAPI refuses a request that doesn't fit this form."""

    messages: list[Message] = Field(min_length=1)


@app.get("/health")
def health():
    """Says the app is running. Monitoring tools call this every few seconds."""
    return {"status": "ok"}


@app.post("/v1/chat/completions")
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
