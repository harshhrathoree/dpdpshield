"""Tests for the public demo."""

import json
import re
import uuid
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

import httpx2
import pytest
from fastapi.testclient import TestClient

from demo import main as demo
from shield import main as shield
from shield.call_log import log_call
from shield.consent import give_consent
from shield.llm_client import make_client
from shield.masking import TYPES

# All values here are made up.
TEXT = "mera pan ABCPK1234F, phone 98765 43210, upi rahul92@okaxis"
MASKED = "mera pan [PAN_1], phone [PHONE_1], upi [UPI_1]"


@pytest.fixture(autouse=True)
def sent(database, monkeypatch):
    """A pretend LLM that repeats the user's message. The list holds what it received."""
    sent = []

    def answer(request):
        messages = json.loads(request.content)["messages"]
        sent.append(messages)
        choice = {"message": {"content": "Mil gaya: " + messages[-1]["content"]}}
        return httpx2.Response(200, json={"choices": [choice]})

    transport = httpx2.MockTransport(answer)
    monkeypatch.setattr(shield, "llm", make_client(shield.settings, transport=transport))
    return sent


@pytest.fixture
def visitor():
    # https, because the cookie only travels encrypted.
    return TestClient(demo.app, base_url="https://testserver")


another_visitor = visitor


def send(visitor, text=TEXT):
    return visitor.post("/demo/send", json={"text": text, "agreed": True})


def count_rows(database):
    return database.execute(
        "SELECT (SELECT count(*) FROM consents), (SELECT count(*) FROM calls)"
    ).fetchone()


def test_preview_shows_what_the_llm_would_see(visitor, sent, database, monkeypatch):
    # It must work without the database: nothing may be saved before the visitor agrees.
    monkeypatch.setattr(shield, "pool", None)
    response = visitor.post("/demo/preview", json={"text": TEXT})
    assert response.json() == {"masked": MASKED}
    assert "set-cookie" not in response.headers
    assert sent == []
    assert count_rows(database) == (0, 0)


def test_llm_gets_exactly_what_the_preview_showed(visitor, sent):
    response = send(visitor)
    assert response.status_code == 200
    assert response.json() == {"reply": "Mil gaya: " + TEXT}
    [messages] = sent
    assert [message["role"] for message in messages] == ["system", "user"]
    assert messages[1]["content"] == MASKED


@pytest.mark.parametrize(
    "body",
    [
        {"text": TEXT},
        {"text": TEXT, "agreed": False},
        {"text": TEXT, "agreed": None},
        {"text": "", "agreed": True},
        {"text": "a" * 501, "agreed": True},
        {"text": TEXT, "agreed": True, "masked": TEXT},
    ],
)
def test_nothing_happens_without_consent_or_with_a_bad_form(visitor, sent, database, body):
    response = visitor.post("/demo/send", json=body)
    assert response.status_code == 422
    assert "ABCPK1234F" not in response.text
    assert sent == []
    assert count_rows(database) == (0, 0)


def test_cookie_is_random_and_well_protected(visitor, another_visitor):
    cookie = send(visitor).headers["set-cookie"]
    for word in ("HttpOnly", "Secure", "SameSite=strict", "Max-Age=86400"):
        assert word in cookie
    first = visitor.cookies["visitor"]
    assert uuid.UUID(first).version == 4
    send(another_visitor)
    assert another_visitor.cookies["visitor"] != first
    # The same visitor keeps their ID.
    send(visitor)
    assert visitor.cookies["visitor"] == first


def test_visitor_sees_only_their_own_rows(visitor, another_visitor):
    send(visitor)
    send(another_visitor, "hello")
    stored = visitor.get("/demo/stored").json()
    assert stored["user_id"] == visitor.cookies["visitor"]
    assert [row["purpose"] for row in stored["consents"]] == ["demo_chat"]
    [call] = stored["calls"]
    assert call["status"] == "answered"
    assert call["pii_counts"] == {"PAN": 1, "PHONE": 1, "UPI": 1}


def test_new_visitor_has_no_rows(visitor, another_visitor):
    send(another_visitor)
    assert visitor.get("/demo/stored").json() == {"user_id": None, "consents": [], "calls": []}


def test_visitor_can_send_five_messages_a_day(visitor, another_visitor, sent):
    assert [send(visitor).status_code for _ in range(6)] == [200] * 5 + [429]
    assert len(sent) == 5
    assert send(another_visitor).status_code == 200


def test_everyone_together_can_send_ninety_messages_a_day(visitor, sent, database):
    database.execute("INSERT INTO demo_sends VALUES (current_date, 80)")
    database.execute("INSERT INTO demo_sends VALUES (current_date - 1, 90)")

    def one_send(_):
        return send(TestClient(demo.app, base_url="https://testserver")).status_code

    with ThreadPoolExecutor(8) as threads:
        statuses = Counter(threads.map(one_send, range(30)))
    assert statuses == {200: 10, 429: 20}
    assert len(sent) == 10
    # A refused visitor leaves no trace, and the preview still works.
    assert count_rows(database) == (10, 10)
    assert visitor.post("/demo/preview", json={"text": TEXT}).status_code == 200


def test_old_demo_rows_are_deleted_and_nothing_else(visitor, database):
    send(visitor)
    give_consent(database, "user-1", "loan_support")
    log_call(database, "user-1", "loan_support", "answered")
    database.execute("UPDATE consents SET given_at = now() - interval '25 hours'")
    database.execute("UPDATE calls SET created_at = now() - interval '25 hours'")
    send(visitor)
    assert count_rows(database) == (2, 2)
    send(visitor)
    rows = database.execute("SELECT user_id FROM calls ORDER BY id").fetchall()
    assert rows == [("user-1",)] + [(visitor.cookies["visitor"],)] * 2


def test_erasing_removes_only_this_visitor(visitor, another_visitor, database):
    send(visitor)
    send(another_visitor)
    response = visitor.delete("/demo/me")
    assert response.json()["erased"] == {"consents": 1, "calls": 1}
    assert "visitor" not in visitor.cookies
    assert count_rows(database) == (1, 1)
    assert len(another_visitor.get("/demo/stored").json()["calls"]) == 1


def test_erasing_without_a_visit_saves_nothing(visitor, database):
    assert visitor.delete("/demo/me").status_code == 404
    assert database.execute("SELECT count(*) FROM receipts").fetchone() == (0,)


@pytest.mark.parametrize("cookie", ["user-1", "9876543210", "' OR 1=1 --", "a" * 5000])
def test_made_up_cookie_is_refused(visitor, sent, cookie):
    response = visitor.get("/demo/stored", headers={"Cookie": f"visitor={cookie}"})
    assert response.status_code == 422
    assert cookie not in response.text


@pytest.mark.parametrize(
    "path", ["/v1/chat/completions", "/consents", "/users", "/docs", "/openapi.json"]
)
def test_proxy_addresses_do_not_exist_here(visitor, path):
    key = {"Authorization": "Bearer fake-key-for-tests-only-0123456789"}
    for method in ("GET", "POST", "DELETE"):
        assert visitor.request(method, path, headers=key).status_code == 404


def test_errors_and_logs_never_repeat_the_message(visitor, monkeypatch, caplog):
    def broken(*anything):
        raise ValueError(TEXT)

    caplog.set_level("DEBUG")
    send(visitor)
    visitor.post("/demo/send", json={"text": TEXT})
    monkeypatch.setattr(shield, "mask", broken)
    response = send(visitor)
    assert response.status_code == 500
    for value in ("ABCPK1234F", "98765 43210", "rahul92@okaxis"):
        assert value not in response.text + caplog.text
    assert visitor.cookies["visitor"] not in caplog.text


@pytest.mark.parametrize("path", ["/", *(f"/files/{name}" for name in demo.PAGE_FILES)])
def test_page_files_are_safe_to_show(visitor, path):
    response = visitor.get(path)
    assert response.status_code == 200
    rules = response.headers["content-security-policy"].split("; ")
    for rule in ("default-src 'none'", "script-src 'self'", "font-src 'self'", "frame-ancestors 'none'"):
        assert rule in rules
    assert response.headers["x-content-type-options"] == "nosniff"
    # Looking at the page sets no cookie, and the page contains no key.
    assert "set-cookie" not in response.headers
    for key in (shield.settings.shield_api_key, shield.settings.llm_api_key):
        assert key.get_secret_value().encode() not in response.content


def test_page_has_no_code_that_the_browser_would_block(visitor):
    html = visitor.get("/").text
    assert re.findall(r"<script[^>]*>[^<]", html) == []
    assert re.findall(r"<style|\sstyle=|\son\w+=", html) == []


def test_page_never_turns_text_into_html(visitor):
    script = visitor.get("/files/page.js").text
    for danger in ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write", "eval("):
        assert danger not in script


def test_page_marks_every_kind_of_label(visitor):
    # A new type in the shield must also be added to the page.
    [types] = re.findall(r"\(\?:([A-Z|]+)\)", visitor.get("/files/page.js").text)
    assert sorted(types.split("|")) == sorted(TYPES.split("|"))


def test_every_detail_in_the_examples_is_hidden(visitor):
    script = visitor.get("/files/page.js").text
    examples = re.findall(r'^  "(.+)",$', script, re.MULTILINE)
    masked = [visitor.post("/demo/preview", json={"text": text}).json()["masked"] for text in examples]
    labels = [re.findall(rf"\[({TYPES})_1\]", text) for text in masked]
    assert labels == [["AADHAAR", "PAN", "UPI"], ["ACCOUNT", "IFSC", "PHONE"], ["PHONE", "ACCOUNT"]]
    # Apart from the numbers in the labels, no digit is left.
    assert not re.search(r"\d", re.sub(r"\[\w+\]", "", "".join(masked)))


@pytest.mark.parametrize("name", ["main.py", "../main.py", "..%2Fmain.py", "anek-license.txt", ".env"])
def test_other_files_can_not_be_downloaded(visitor, name):
    assert visitor.get(f"/files/{name}").status_code == 404


def test_page_loads_nothing_from_other_websites(visitor):
    html = visitor.get("/").text
    loaded = re.findall(r'<(?:link|script|img)[^>]+(?:href|src)="([^"]+)"', html)
    loaded += re.findall(r"url\(([^)]+)\)", visitor.get("/files/page.css").text)
    names = [path.removeprefix("/files/") for path in loaded]
    assert names and set(names) <= set(demo.PAGE_FILES)


def test_dots_show_the_score_of_the_exam(visitor):
    # One dot for each value: 375 in the exam, 13 of them leaked (docs/TESTING.md, 6.1).
    html = visitor.get("/").text
    [leaked] = re.findall(r'class="leaked" d="([^"]+)"', html)
    assert (html.count("h0"), leaked.count("h0")) == (375, 13)
    hidden = [int(number) for number in re.findall(r"<strong>(\d+) of \d+</strong>", html)]
    assert sum(hidden) == 375 - 13


def test_scenes_at_the_top_show_what_the_shield_really_does(visitor):
    script = visitor.get("/files/page.js").text
    scenes = re.findall(r'{ text: "(.+?)", labels: \[(.+?)\], reply: "(.+?)" }', script)
    assert len(scenes) == script.count("{ text: ") == 5
    for text, labels, reply in scenes:
        labels = json.loads(f"[{labels}]")
        real = re.sub(r"{(.+?)}", r"\1", text)
        shown = re.sub(r"{.+?}", lambda _, left=iter(labels): f"[{next(left)}]", text)
        assert visitor.post("/demo/preview", json={"text": real}).json() == {"masked": shown}
        # The answer uses only labels that the message had.
        assert set(re.findall(r"{(.+?)}", reply)) <= set(labels)
