"""Checks that fake values look right and that the answer key is exact."""

import re

import pytest

from eval.fill_values import STYLES, fill, load_messages
from shield.checksum import is_valid_aadhaar

# What each type looks like once spaces and dashes are removed.
SHAPES = {
    "AADHAAR": r"[2-9]\d{11}",
    "PAN": r"[A-Z]{3}[PCHFT][A-Z]\d{4}[A-Z]",
    "PHONE": r"[6-9]\d{9}",
    "UPI": r"[a-z0-9]+@[a-z]+",
    "ACCOUNT": r"\d{11,16}",
    "IFSC": r"[A-Z]{4}0\d{6}",
}
ALL_PLACEHOLDERS = [(t, s) for t in STYLES for s in sorted(STYLES[t])]


def to_english_digits(value):
    return "".join(str(int(c)) if c.isdecimal() else c for c in value)


def only_value(placeholder, message_id):
    text, answers = fill(placeholder, message_id)
    assert text == answers[0]["value"]
    return text


@pytest.mark.parametrize("pii_type, style", ALL_PLACEHOLDERS)
def test_every_type_and_style_has_the_right_shape(pii_type, style):
    for i in range(200):
        value = only_value(f"{{{pii_type}:{style}}}", f"shape-{i}")
        cleaned = to_english_digits(re.sub(r"[ -]", "", value))
        if style == "lower":
            assert value == value.lower()
            cleaned = cleaned.upper()
        assert re.fullmatch(SHAPES[pii_type], cleaned), value
        if style in ("spaced", "messy"):
            assert " " in value
        if style == "dashed":
            assert "-" in value


def test_aadhaar_last_digit_is_right_except_for_typos():
    for i in range(200):
        assert is_valid_aadhaar(only_value("{AADHAAR}", f"a-{i}"))
        assert not is_valid_aadhaar(only_value("{AADHAAR:typo}", f"a-{i}"))


def test_hindi_style_uses_hindi_digits():
    value = only_value("{PHONE:hindi}", "h-1")
    assert re.fullmatch("[०-९]{10}", value)
    # The same ID in plain style is the same number.
    assert to_english_digits(value) == only_value("{PHONE}", "h-1")


def test_answers_point_to_the_exact_place():
    template = "मेरा PAN {PAN:lower} hai, +91 {PHONE:spaced} aur {UPI}. order 45821"
    text, answers = fill(template, "place-1")
    assert [a["type"] for a in answers] == ["PAN", "PHONE", "UPI"]
    for answer in answers:
        assert text[answer["start"] : answer["end"]] == answer["value"]
    # Everything outside the answers is exactly what the template said.
    pan, phone, upi = [a["value"] for a in answers]
    assert text == f"मेरा PAN {pan} hai, +91 {phone} aur {upi}. order 45821"


def test_same_id_gives_the_same_message_and_other_ids_differ():
    assert fill("{AADHAAR} {PAN}", "x-1") == fill("{AADHAAR} {PAN}", "x-1")
    assert fill("{AADHAAR} {PAN}", "x-1") != fill("{AADHAAR} {PAN}", "x-2")


def test_message_without_pii_is_unchanged():
    assert fill("order 45821 kab aayega", "n-1") == ("order 45821 kab aayega", [])


@pytest.mark.parametrize("bad", ["{AADHAR}", "{pan}", "{PAN:hindi}", "{PAN", "{UPI:Spaced}"])
def test_mistyped_placeholder_stops_with_an_error(bad):
    with pytest.raises(ValueError):
        fill(f"mera number {bad} hai", "bad-1")


def test_load_messages_reads_a_file(tmp_path):
    file = tmp_path / "messages.jsonl"
    file.write_text(
        '{"id": "t-1", "lang": "hindi", "template": "मेरा pan {PAN}"}\n'
        '{"id": "t-2", "lang": "english", "template": "hello"}\n',
        encoding="utf-8",
    )
    first, second = load_messages(file)
    assert first["text"].startswith("मेरा pan ") and first["answers"][0]["type"] == "PAN"
    assert second == {"id": "t-2", "lang": "english", "text": "hello", "answers": []}


def test_repeated_id_is_refused(tmp_path):
    file = tmp_path / "messages.jsonl"
    line = '{"id": "t-1", "lang": "english", "template": "a"}\n'
    file.write_text(line + line)
    with pytest.raises(ValueError):
        load_messages(file)
