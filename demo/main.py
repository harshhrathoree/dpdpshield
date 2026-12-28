"""A public page where anyone can try DPDP Shield with made-up data.

Start it with: uv run uvicorn demo.main:app --reload

It is a small app in front of DPDP Shield and calls the same functions that the proxy
uses. The proxy's own addresses don't exist here, so there is no API key to guess.
"""

import uuid
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated, Literal

from fastapi import Cookie, FastAPI, HTTPException, Response
from fastapi.responses import FileResponse
from pydantic import BaseModel, ConfigDict, Field

from demo.limits import create_table, delete_old_rows, take_turn
from shield import main as shield

FOLDER = Path(__file__).parent
PURPOSE = "demo_chat"
ONE_DAY = 24 * 60 * 60  # seconds

# The labels are described, not shown. A label written here, such as the one for a PAN,
# would count as already used, and the visitor's own labels would start at number 2.
INSTRUCTIONS = """You are the support assistant of a small loan app. This is a demo.
Answer in at most 3 short sentences, in the language of the user. If the user writes
Hindi in English letters, as in "mera loan atka hai", write your Hindi in English letters
too, and never in Devanagari. Use Devanagari only if the user does.
A word in square brackets with a number, in capitals, stands for a real detail that is
hidden from you, such as an ID or an account. Treat it as the real detail. When you
mention it, copy it exactly, with its brackets. Never ask for more personal details."""


@asynccontextmanager
async def lifespan(app):
    """Opens and closes the database together with the page."""
    async with shield.lifespan(app):
        with shield.pool.connection() as connection:
            create_table(connection)
            delete_old_rows(connection, PURPOSE)
        yield


app = FastAPI(
    title="DPDP Shield demo",
    lifespan=lifespan,
    max_body_size=10_000,
    # The same safe answers to errors as the proxy: never repeat what was sent.
    exception_handlers=shield.app.exception_handlers,
    # No pages that describe the addresses. Visitors don't need them.
    openapi_url=None,
)
app.middleware("http")(shield.log_safely)


class Text(BaseModel):
    model_config = ConfigDict(extra="forbid")

    text: str = Field(min_length=1, max_length=500)


class AgreedText(Text):
    # Only "true" fits this form, so nothing can be sent without the visitor's consent.
    agreed: Literal[True]


# The visitor's random ID. A cookie that isn't one of ours is refused.
Visitor = Annotated[
    str | None, Cookie(pattern="^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[0-9a-f]{4}-[0-9a-f]{12}$")
]


# The browser may load scripts, styles, fonts and pictures only from us, talk only to us,
# and never show this page inside another website.
PAGE_HEADERS = {
    "Content-Security-Policy": (
        "default-src 'none'; script-src 'self'; style-src 'self'; font-src 'self'; "
        "img-src 'self'; connect-src 'self'; form-action 'self'; base-uri 'none'; "
        "frame-ancestors 'none'"
    ),
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
}
# Only these files can be downloaded, with their types. Nothing else in the folder can.
PAGE_FILES = {
    "page.css": "text/css",
    "page.js": "text/javascript",
    "icon.svg": "image/svg+xml",
    "share.png": "image/png",
    "anek-latin.woff2": "font/woff2",
    "anek-devanagari.woff2": "font/woff2",
}


@app.get("/")
def page():
    return FileResponse(FOLDER / "page.html", headers=PAGE_HEADERS)


@app.get("/files/{name}")
def page_file(name: str):
    if name not in PAGE_FILES:
        raise HTTPException(404)
    return FileResponse(FOLDER / "files" / name, media_type=PAGE_FILES[name], headers=PAGE_HEADERS)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/demo/preview")
def preview(body: Text):
    """Shows what the LLM would see. Nothing is saved, and nothing is sent to the LLM."""
    masked_texts, _ = shield.mask([body.text])
    return {"masked": masked_texts[0]}


@app.post("/demo/send")
def send(body: AgreedText, response: Response, visitor: Visitor = None):
    """Records the visitor's consent, and sends the masked message to the LLM."""
    visitor = visitor or str(uuid.uuid4())
    with shield.pool.connection() as connection:
        delete_old_rows(connection, PURPOSE)
        refused = take_turn(connection, visitor, PURPOSE)
    if refused:
        raise HTTPException(429, refused)

    # The browser keeps the ID, but its scripts can't read it (httponly), other websites
    # can't make use of it (samesite), and it only travels encrypted (secure).
    response.set_cookie(
        "visitor", visitor, max_age=ONE_DAY, httponly=True, samesite="strict", secure=True
    )
    shield.give(visitor, PURPOSE)
    messages = [
        {"role": "system", "content": INSTRUCTIONS},
        {"role": "user", "content": body.text},
    ]
    # Masks the text again. We don't trust a masked text that comes from the browser.
    answer = shield.chat_completions(shield.ChatRequest(messages=messages), visitor, PURPOSE)
    return {"reply": answer["choices"][0]["message"]["content"]}


@app.get("/demo/stored")
def stored(visitor: Visitor = None):
    """Shows the visitor every row that we have about them."""
    with shield.pool.connection() as connection:
        consents = connection.execute(
            "SELECT purpose, given_at, withdrawn_at FROM consents WHERE user_id = %s ORDER BY id",
            [visitor],
        ).fetchall()
        calls = connection.execute(
            """
            SELECT purpose, created_at, status, pii_counts FROM calls
            WHERE user_id = %s ORDER BY id
            """,
            [visitor],
        ).fetchall()
    return {
        "user_id": visitor,
        "consents": [
            {"purpose": purpose, "given_at": given_at, "withdrawn_at": withdrawn_at}
            for purpose, given_at, withdrawn_at in consents
        ],
        "calls": [
            {"purpose": purpose, "created_at": created_at, "status": status, "pii_counts": counts}
            for purpose, created_at, status, counts in calls
        ],
    }


@app.delete("/demo/me")
def erase_me(response: Response, visitor: Visitor = None):
    """Erases everything about the visitor, and returns the receipt."""
    if visitor is None:
        raise HTTPException(404, "Nothing is stored about you")
    receipt = shield.erase(visitor)
    response.delete_cookie("visitor", httponly=True, samesite="strict", secure=True)
    return receipt
