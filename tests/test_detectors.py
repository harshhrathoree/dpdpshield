"""Checks what the detector finds and what it leaves alone.

All values are made up, except one public code of a Reserve Bank branch.
"""

import pytest

from eval.fill_values import load_messages
from shield.detectors import PATTERNS, find_pii


def found(text):
    return [(match["type"], match["value"]) for match in find_pii(text)]


@pytest.mark.parametrize(
    "text, value",
    [
        ("mera pan ABCPK1234F hai", "ABCPK1234F"),
        ("mera pan abcpk1234f hai", "abcpk1234f"),
        ("pan ABCPK 1234 F hai", "ABCPK 1234 F"),
        ("pan ABCPK-1234-F hai", "ABCPK-1234-F"),
        ("PAN:ABCPK1234F,naam galat hai", "ABCPK1234F"),
        # Other text touching the value.
        ("panABCPK1234Fhai", "ABCPK1234F"),
        ("मेरा पैनABCPK1234Fहै", "ABCPK1234F"),
        ("पैनABCPK 1234 Fहै", "ABCPK 1234 F"),
        ("pan ABCPK१२३४F hai", "ABCPK१२३४F"),
        ("pan abcpk१२३४f hai", "abcpk१२३४f"),
        # A GSTIN (business tax number) contains the owner's PAN.
        ("gst no 27ABCPK1234F1Z5", "ABCPK1234F"),
    ],
)
def test_finds_pan(text, value):
    assert found(text) == [("PAN", value)]


@pytest.mark.parametrize("holder", "ABCFGHJLPT")
def test_finds_every_kind_of_pan_holder(holder):
    # Small letters test the joined part of the pattern, and gaps test the spaced part.
    for value in (f"XYZ{holder}K1234F".lower(), f"XYZ{holder}K 1234 F"):
        assert found(value) == [("PAN", value)]


@pytest.mark.parametrize(
    "text, value",
    [
        ("ifsc SBIN0123456 hai", "SBIN0123456"),
        ("ifsc sbin0123456 hai", "sbin0123456"),
        ("ifsc SBIN 0123456 hai", "SBIN 0123456"),
        ("ifsc SBIN-0123456 hai", "SBIN-0123456"),
        ("ifscSBIN0123456me bhejo", "SBIN0123456"),
        ("आईएफएससी SBIN0123456है", "SBIN0123456"),
        # The branch part can have letters. This is the Reserve Bank's own code.
        ("ifsc RBIS0BLPA01 hai", "RBIS0BLPA01"),
        ("ifsc rbis0blpa01 hai", "rbis0blpa01"),
    ],
)
def test_finds_ifsc(text, value):
    assert found(text) == [("IFSC", value)]


@pytest.mark.parametrize(
    "text",
    [
        "",
        "PAN ko Aadhaar se link kaise kare?",
        "ABCDK1234F",  # D is not a kind of PAN holder
        "ABCPK123F",  # one digit short
        "ABCPK12345",  # no letter at the end
        "total 5000 h",
        "march 2026 k baad",
        "MARCH 2026 KE BAAD",
        "APPROACH 2026 K",
        "SBIN1123456",  # the 5th character must be zero
        "SBIN012345",  # one character short
        "call09309129256",  # a phone number
        "CALL 09309129256",
        "paid 0123456",
        "AMOUNT 0123456",
    ],
)
def test_leaves_other_text_alone(text):
    assert found(text) == []


def test_says_exactly_where_each_value_is_in_order():
    text = "ifsc SBIN0123456, pan ABCPK1234F, wife ka pan XYZPK5678L"
    matches = find_pii(text)
    assert [match["type"] for match in matches] == ["IFSC", "PAN", "PAN"]
    for match in matches:
        assert text[match["start"] : match["end"]] == match["value"]


def test_practice_messages_match_the_answer_key():
    # Only the types we can detect so far. Never use the exam file here.
    for message in load_messages("eval/messages_dev.jsonl"):
        expected = [answer for answer in message["answers"] if answer["type"] in PATTERNS]
        assert find_pii(message["text"]) == expected, message["id"]
