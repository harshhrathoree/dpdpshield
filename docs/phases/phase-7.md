# Phase 7: A public demo

Finished on 2026-12-29. The code below is shown as it was at the end of this phase, with its comments left out.

## What we achieved

**Goal:** one link where anyone can try DPDP Shield with made-up data.

- **It is online:** https://dpdpshield-gateway.vercel.app
- A visitor types a message, sees exactly what the AI would get, agrees, sends it, sees what we stored, and can erase it.
- The keys stay on the server. The browser never gets them.
- 565 automated tests, all passing. We also checked the page by hand in Chrome and WebKit, the engine of Safari.

**What it still can't do**

- Stop someone from typing real data. We can only warn, and show the masked text first.
- Find names, addresses, emails, and some bank account numbers. The detector is the same as in Phase 6.
- Serve many people: 90 messages a day for everyone together. One person can use them all up. The preview has no limit.
- Update itself. A new version goes online only when someone runs a command.

| Subtask | Result |
|---|---|
| 7.1 | Settings for a database on the internet, and a limit on reply length |
| 7.2 | The demo's server part |
| 7.3 | Limits, and cleanup after one day |
| 7.4 | The page |
| 7.5 | Vercel and Neon |
| 7.6 | Tests on the live link, and this guide |

## How the files work together

```
Browser: page.html, page.css, page.js
   | 1. POST /demo/preview   -> the masked text. Nothing is saved or sent on.
   | 2. POST /demo/send      -> needs "agreed": true
   v
demo/main.py  -->  demo/limits.py   (is a turn left? delete old rows)
              -->  shield/main.py   (the same consent, masking, log and erasure as the proxy)
                       |                          |
                       v                          v
              Neon, Singapore             Groq, USA
              (counts, no text)           (text with labels)
```

`demo/main.py` calls the functions of `shield/main.py` directly. The proxy's own addresses don't exist on the public site, so there is no key to guess there.

---

## `shield/`: what is new (7.1)

New in `config.py`:

```python
    postgres_host: str = "127.0.0.1"
    postgres_port: int = 5435
    postgres_user: str = "shield"
    postgres_database: str = "shield"
    postgres_encrypted: bool = False
```

New in `database.py`:

```python
ENCRYPTED = {
    "sslmode": "verify-full",
    "sslrootcert": ssl.get_default_verify_paths().cafile or "system",
}
```

- All these settings have a default, so nothing changes for people who use Docker.
- `verify-full` encrypts the connection, and also checks that the server really is Neon. Encryption alone doesn't help if you are talking to an impostor.
- `sslrootcert` is the computer's list of organisations it trusts to confirm who a server is. Without one, connecting fails. It never continues unprotected.
- `llm_max_tokens`, also in `config.py`, limits how long a reply may get. `llm_client.py` passes it to the LLM.

---

## `demo/main.py` (7.2)

**What it does:** the demo's web addresses.

```python
INSTRUCTIONS = """You are the support assistant of a small loan app. This is a demo.
Answer in at most 3 short sentences, in the language of the user. If the user writes
Hindi in English letters, as in "mera loan atka hai", write your Hindi in English letters
too, and never in Devanagari. Use Devanagari only if the user does.
A word in square brackets with a number, in capitals, stands for a real detail that is
hidden from you, such as an ID or an account. Treat it as the real detail. When you
mention it, copy it exactly, with its brackets. Never ask for more personal details."""


@asynccontextmanager
async def lifespan(app):
    async with shield.lifespan(app):
        with shield.pool.connection() as connection:
            create_table(connection)
            delete_old_rows(connection, PURPOSE)
        yield
```

- `INSTRUCTIONS` is the **system prompt**: what we tell the LLM before the visitor's message.
- It describes the labels without showing one. A label written here would count as used, and the visitor's first PAN would become `[PAN_2]`.
- **The part about English letters came in 7.6.** Before, we only asked for "the language and script of the user", and all three Hinglish messages we tried were answered in Hindi script. With the clearer text, all three were right.
- `lifespan` runs when the app starts: it opens the database, creates the demo's table and deletes old rows.

```python
class Text(BaseModel):
    model_config = ConfigDict(extra="forbid")

    text: str = Field(min_length=1, max_length=500)


class AgreedText(Text):
    agreed: Literal[True]


Visitor = Annotated[
    str | None, Cookie(pattern="^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[0-9a-f]{4}-[0-9a-f]{12}$")
]
```

- `max_length=500` refuses long messages.
- `Literal[True]` means that only `true` is accepted. Without the ticked box, the server refuses, even if someone skips our page and calls the address directly.
- `Visitor` is the random ID from the cookie. Anything that doesn't look like one of our IDs is refused.

```python
PAGE_HEADERS = {
    "Content-Security-Policy": (
        "default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; "
        "img-src 'self'; form-action 'self'; base-uri 'none'; frame-ancestors 'none'"
    ),
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
}
```

- These rules go to the browser with the page. `default-src 'none'` forbids everything, and the next parts allow only our own files.
- `frame-ancestors 'none'` stops other websites from showing our page inside theirs.

```python
@app.post("/demo/preview")
def preview(body: Text):
    masked_texts, _ = shield.mask([body.text])
    return {"masked": masked_texts[0]}


@app.post("/demo/send")
def send(body: AgreedText, response: Response, visitor: Visitor = None):
    visitor = visitor or str(uuid.uuid4())
    with shield.pool.connection() as connection:
        delete_old_rows(connection, PURPOSE)
        refused = take_turn(connection, visitor, PURPOSE)
    if refused:
        raise HTTPException(429, refused)

    response.set_cookie(
        "visitor", visitor, max_age=ONE_DAY, httponly=True, samesite="strict", secure=True
    )
    shield.give(visitor, PURPOSE)
    messages = [
        {"role": "system", "content": INSTRUCTIONS},
        {"role": "user", "content": body.text},
    ]
    answer = shield.chat_completions(shield.ChatRequest(messages=messages), visitor, PURPOSE)
    return {"reply": answer["choices"][0]["message"]["content"]}
```

- `preview` only masks. It doesn't touch the database or the LLM.
- `send` first checks the limits, then sets the cookie, records the consent, and calls the same function as the proxy.
- **Why it masks again:** the browser sends the original text, not the masked one. A visitor could change the masked text, so we never trust it.
- `httponly` hides the cookie from scripts, `samesite` stops other websites from using it, and `secure` sends it only over an encrypted connection.

```python
@app.get("/demo/stored")
def stored(visitor: Visitor = None):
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
    if visitor is None:
        raise HTTPException(404, "Nothing is stored about you")
    receipt = shield.erase(visitor)
    response.delete_cookie("visitor", httponly=True, samesite="strict", secure=True)
    return receipt
```

- `stored` shows only the rows of the ID in the cookie. `%s` hands the ID to Postgres separately, so it can never run as a command.
- `erase_me` uses the erasure from Phase 5, and deletes the cookie too.

---

## `demo/limits.py` (7.3)

**What it does:** keeps the demo inside Groq's free plan, and deletes old rows.

```python
SENDS_A_DAY = 90
SENDS_A_VISITOR = 5


def create_table(connection):
    connection.execute(
        """
        SELECT pg_advisory_xact_lock(4203);
        CREATE TABLE IF NOT EXISTS demo_sends (
            day   date PRIMARY KEY,
            sends integer NOT NULL
        )
        """
    )


def take_turn(connection, visitor, purpose):
    [sent] = connection.execute(
        """
        SELECT count(*) FROM calls
        WHERE user_id = %s AND purpose = %s AND created_at > now() - interval '1 day'
        """,
        [visitor, purpose],
    ).fetchone()
    if sent >= SENDS_A_VISITOR:
        return f"You can send {SENDS_A_VISITOR} messages a day"

    row = connection.execute(
        """
        INSERT INTO demo_sends (day, sends) VALUES (current_date, 1)
        ON CONFLICT (day) DO UPDATE SET sends = demo_sends.sends + 1
        WHERE demo_sends.sends < %s
        RETURNING sends
        """,
        [SENDS_A_DAY],
    ).fetchone()
    if row is None:
        return "The demo has reached its limit for today"
    return None


def delete_old_rows(connection, purpose):
    connection.execute(
        "DELETE FROM consents WHERE purpose = %s AND given_at < now() - interval '1 day'",
        [purpose],
    )
    connection.execute(
        "DELETE FROM calls WHERE purpose = %s AND created_at < now() - interval '1 day'",
        [purpose],
    )
```

- **Why the count is in the database:** Vercel may run several copies of the app. Each copy has its own memory, so they would all count alone.
- **Why one single command:** "read the number, then add one" goes wrong if two visitors do it at the same moment. Here Postgres does both at once, and only if fewer than 90 were sent.
- `pg_advisory_xact_lock` lets only one copy create the table at a time.
- `delete_old_rows` deletes only rows with the demo's purpose.

---

## `demo/page.html` (7.4)

**What it does:** the content of the page. This is the middle part:

```html
  <form id="write">
    <div class="pair">
      <section class="sheet">
        <h2><label for="text">You write</label></h2>
        <textarea id="text" rows="6" maxlength="500" required spellcheck="false" aria-describedby="warning"></textarea>
        <p class="count"><span id="count">0</span> of 500 letters</p>
      </section>
      <section class="sheet ai" aria-live="polite">
        <h2>The AI gets</h2>
        <p id="masked" class="message empty">Press “See what the AI gets”.</p>
        <p id="found" class="count"></p>
      </section>
    </div>
    <p id="warning" class="warning"><strong>Don’t use real details, yours or anyone’s.</strong> The shield doesn’t look for names, addresses or emails, and it misses some bank account numbers.</p>
    <div class="buttons">
      <button type="submit" class="main">See what the AI gets</button>
      <button type="button" id="example">Fill in a made-up message</button>
    </div>
  </form>

  <form id="ask" hidden>
    <h2>Send it to the AI?</h2>
    <label class="agree">
      <input type="checkbox" id="agreed">
      <span>I agree that the text under “The AI gets” is sent to Groq, an AI company in the USA, and that a record without my text is saved.</span>
    </label>
    <div class="buttons">
      <button type="submit" id="send" class="main" disabled>Send to the AI</button>
    </div>
  </form>
```

- `hidden` keeps the second form away until the visitor has seen the preview.
- `maxlength` helps the visitor. The real check is on the server, because anyone can change a page in their own browser.
- `aria-live` tells screen readers, which read a page aloud, that this text will change.
- The rest of the file holds the answer, the stored rows, the receipt, the exam score and the privacy note.

## `demo/page.css` (7.4)

**What it does:** the look. Two parts matter most:

```css
@media (min-width: 46rem) { .pair { grid-template-columns: 1fr 1fr; } }
```

```css
@media (max-width: 30rem) {
  .scroll table { font-size: .875rem; }
  .scroll th, .scroll td { padding-right: .6rem; }
}
```

- `@media` applies a rule only on some screens. On a wide one, the two boxes stand side by side. On a phone, the table gets smaller, because its last column was cut off at first.
- `prefers-color-scheme: dark`, near the top of the file, uses other colours if the visitor's device is in dark mode.

## `demo/page.js` (7.4)

**What it does:** the behaviour of the page.

```js
function showWithLabels(element, text) {
  element.replaceChildren();
  element.classList.remove("empty");
  const parts = text.split(/(\[(?:AADHAAR|PAN|PHONE|UPI|ACCOUNT|IFSC)_\d+\])/);
  parts.forEach((part, i) => {
    if (i % 2 === 0) {
      element.append(part);
    } else {
      const label = document.createElement("span");
      label.className = "label";
      label.textContent = part;
      element.append(label);
    }
  });
  return (parts.length - 1) / 2;
}

function textChanged() {
  get("count").textContent = get("text").value.length;
  get("masked").textContent = "Press “See what the AI gets”.";
  get("masked").classList.add("empty");
  get("found").textContent = "";
  get("agreed").checked = false;
  get("send").disabled = true;
  show("ask", false);
  show("answer", false);
}
```

- `showWithLabels` cuts the text at each label and shows the labels in violet.
- **Why `textContent`:** it always shows text as text. If someone types `<script>`, they see those letters, and nothing runs.
- `textChanged` takes the preview and the consent away when the text changes. So nobody can agree to one text and send another.

```js
get("ask").addEventListener("submit", (event) => {
  event.preventDefault();
  const text = get("text").value;
  withButton(get("send"), "Waiting for the AI…", async () => {
    show("answer", false);
    show("receipt", false);
    const answer = await call("POST", "/demo/send", { text, agreed: get("agreed").checked });
    if (!answer) return;
    get("reply").textContent = answer.reply;
    show("answer", true);
    await showRecord();
  }).then(() => {
    get("send").disabled = !get("agreed").checked;
  });
});
```

- `event.preventDefault()` stops the browser from loading a new page, which is what a form normally does.
- `withButton` switches the button off while we wait, so a double click doesn't send twice.
- The other functions call the server, fill the table of stored rows, and erase.

---

## `.vercelignore`, `vercel.json`, `pyproject.toml` (7.5)

```text
/*
!/demo
!/shield
!/pyproject.toml
!/uv.lock
!/.python-version
!/vercel.json
__pycache__
```

```json
{
  "$schema": "https://openapi.vercel.sh/vercel.json",
  "framework": "fastapi",
  "regions": ["sin1"]
}
```

```toml
[tool.vercel]
entrypoint = "demo.main:app"
```

- `.vercelignore` works like `.dockerignore`: `/*` leaves everything out, and each line with `!` lets one thing in. Private notes and `.env` stay on our computer.
- `framework` is needed because Vercel didn't recognise our app by itself.
- `sin1` is Singapore, where the database is too.
- `entrypoint` names the file, and the app inside it, that Vercel starts.

---

## What we learned

1. **A check that can't fail proves nothing.** Our first search of Vercel's log found no typed text, but only because the search itself had failed.
2. **Look at the page, not only at the tests.** All tests passed while a column was cut off on phones.
3. **Rehearse.** A dry run showed the wrong framework before anything was public.
4. **An LLM needs exact instructions.** "The script of the user" was too vague.

## Check yourself

Try answering these without looking. An interviewer might ask something similar.

1. Why does the browser never see the Groq key?
2. Why does the server mask the text again, although the browser already has the masked one?
3. Why must the consent be checked on the server, if the page has a box for it?
4. What could go wrong if the daily count were kept in memory?
5. What does `verify-full` check that encryption alone doesn't?
6. What do `httponly`, `samesite` and `secure` each protect against?
7. Someone types `<script>` into the box. Which two things stop it from running?
8. Why is a list of allowed files safer than a list of forbidden ones?

## New terms

- **Deploy:** put a program on a server so others can use it. **Production** is the version that real visitors see.
- **Dry run:** a rehearsal that shows what would happen, without doing it.
- **Environment variable:** a setting stored on the server and not in the code.
- **Region:** the place where a server stands.
- **Serverless:** the host starts copies of the app when visitors come, and stops them when nobody does.
- **Cold start:** the extra wait when the app or the database was asleep.
- **Cookie:** a small value that the browser keeps for a website, and sends back with every request.
- **Certificate:** a proof of who a server is, signed by an organisation that computers trust.
- **XSS (cross-site scripting):** an attack where typed text runs as code on a page.
- **Content Security Policy:** rules that tell the browser what a page may load and run.
- **Rate limit:** how often someone may use a service in a given time.
- **Race condition:** a mistake that happens only when two things run at the same moment.
- **System prompt:** the instructions an LLM gets before the user's message.
