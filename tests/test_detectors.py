"""Checks what the detector finds and what it leaves alone.

All values are made up, except one public code of a Reserve Bank branch.
"""

import pytest

from eval.fill_values import load_messages
from shield.detectors import find_pii

# The types we can detect so far.
BUILT = {"AADHAAR", "PAN", "IFSC", "PHONE"}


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
        "paid 0123456",
        "AMOUNT 0123456",
    ],
)
def test_leaves_other_text_alone(text):
    assert found(text) == []


# 2345 6789 0124 passes the checksum. 2345 6789 0123 fails it, like a typing mistake.
@pytest.mark.parametrize(
    "text, value",
    [
        ("234567890124", "234567890124"),
        ("kyc 2345 6789 0124 hai", "2345 6789 0124"),
        ("kyc 2345-6789-0124 hai", "2345-6789-0124"),
        ("kyc 2345 - 6789 - 0124 hai", "2345 - 6789 - 0124"),
        ("kyc 23 45678 901 24 hai", "23 45678 901 24"),
        ("kyc २३४५६७८९०१२४ hai", "२३४५६७८९०१२४"),
        ("no234567890124hai", "234567890124"),
        # Other numbers next to it.
        ("otp 4829 2345 6789 0124", "2345 6789 0124"),
        ("aadhar otp 4829 2345 6789 0124", "2345 6789 0124"),
    ],
)
def test_finds_aadhaar_that_passes_the_checksum(text, value):
    assert found(text) == [("AADHAAR", value)]


def test_finds_aadhaar_with_a_number_after_it():
    # "6789 0124 15" also looks like a mobile number, so for now we get both.
    # Choosing between overlapping matches is subtask 2.6.
    assert ("AADHAAR", "2345 6789 0124") in found("kyc 2345 6789 0124 15 din se")


@pytest.mark.parametrize(
    "word", ["aadhaar", "Aadhar", "ADHAR", "adhaar", "adhr", "aadhhar", "आधार"]
)
def test_finds_mistyped_aadhaar_near_the_word(word):
    for text in (f"{word} no 2345 6789 0123 hai", f"2345 6789 0123 mera {word} hai"):
        assert found(text) == [("AADHAAR", "2345 6789 0123")]


@pytest.mark.parametrize(
    "text",
    [
        "tracking id 234567890123",  # fails the checksum, and no Aadhaar word
        "udhar 234567890123",  # udhar means a loan
        "aadhar bhej diya. " + "x" * 50 + " order 234567890123",  # the word is too far
        "order 234567890123 " + "x" * 50 + " aadhar bhej diya",
        "aadhar 23456789012",  # 11 digits
        "aadhar 2345678901240",  # 13 digits
    ],
)
def test_leaves_numbers_that_are_not_aadhaar(text):
    assert found(text) == []


@pytest.mark.parametrize(
    "text, value",
    [
        ("mera number 9876543210 hai", "9876543210"),
        ("call 98765 43210 pe", "98765 43210"),
        ("call 98765-43210 pe", "98765-43210"),
        ("call 98 765 4321 0 pe", "98 765 4321 0"),
        ("call 98765 - 43210 pe", "98765 - 43210"),
        ("call ९८७६५४३२१० pe", "९८७६५४३२१०"),
        # The prefix is not part of the value.
        ("+919876543210", "9876543210"),
        ("+91 98765 43210", "98765 43210"),
        ("+91-98765-43210", "98765-43210"),
        ("(+91) 98765 43210", "98765 43210"),
        ("919876543210", "9876543210"),
        ("00919876543210", "9876543210"),
        ("०९८७६५४३२१०", "९८७६५४३२१०"),
        ("+९१ ९८७६५ ४३२१०", "९८७६५ ४३२१०"),
        ("९१९८७६५४३२१०", "९८७६५४३२१०"),
        ("0 98765 43210", "98765 43210"),
        # Not an IFSC, although "call" + 0 + 6 digits has that shape.
        ("call09876543210", "9876543210"),
        ("CALL 09876543210", "9876543210"),
        # Not an Aadhaar, although +91 and the number make 12 digits.
        ("aadhar wala mobile +91 98765 43210", "98765 43210"),
        # Text or other numbers next to it.
        ("9876543210pe call karo", "9876543210"),
        ("mob.98765 43210 3 baje", "98765 43210"),
        ("otp 4829 98765 43210", "98765 43210"),
        ("order 9876543210 pe call karke dena", "9876543210"),
        # The word PNR is there, but this is not the PNR.
        ("pnr +91 9876543210", "9876543210"),
        ("pnr nahi mila, 9876543210 pe call karo", "9876543210"),
    ],
)
def test_finds_mobile_numbers(text, value):
    assert found(text) == [("PHONE", value)]


@pytest.mark.parametrize("first", "6789")
def test_finds_every_first_digit_of_a_mobile_number(first):
    assert found(f"{first}000000000") == [("PHONE", f"{first}000000000")]


@pytest.mark.parametrize(
    "text",
    [
        "5876543210",  # starts with 5
        "987654321",  # 9 digits
        "98765432101",  # 11 digits
        "order 1239876543210",  # the end of a longer number
        "pnr 8524163097",
        "PNR no. 8524163097",
        "pnr number is 8524163097",
        "पीएनआर नंबर 8524163097",
    ],
)
def test_leaves_numbers_that_are_not_mobile(text):
    assert found(text) == []


def test_finds_mobile_numbers_side_by_side():
    # Digits from the middle, "63210 98765", also look like a mobile number.
    assert found("98765 63210 98765 63210") == [("PHONE", "98765 63210")] * 2


def test_finds_a_mobile_number_next_to_an_aadhaar():
    assert found("9876543210 2345 6789 0124") == [
        ("PHONE", "9876543210"),
        ("AADHAAR", "2345 6789 0124"),
    ]


def test_finds_two_aadhaar_numbers_side_by_side():
    text = "2345 6789 0124 2345 6789 0124"
    assert [(m["start"], m["end"]) for m in find_pii(text)] == [(0, 14), (15, 29)]


def test_says_exactly_where_each_value_is_in_order():
    text = "ifsc SBIN0123456, pan ABCPK1234F, kyc 234567890124, wife ka pan XYZPK5678L"
    matches = find_pii(text)
    assert [match["type"] for match in matches] == ["IFSC", "PAN", "AADHAAR", "PAN"]
    for match in matches:
        assert text[match["start"] : match["end"]] == match["value"]


def test_practice_messages_match_the_answer_key():
    # Never use the exam file here.
    for message in load_messages("eval/messages_dev.jsonl"):
        expected = [a for a in message["answers"] if a["type"] in BUILT]
        not_built = [a for a in message["answers"] if a["type"] not in BUILT]
        # Part of a bank account can look like an Aadhaar. Until we can detect accounts
        # (2.5) and choose between overlapping matches (2.6), we skip such matches here.
        # When BUILT has every type, nothing is skipped any more.
        matches = [
            match
            for match in find_pii(message["text"])
            if not any(a["start"] <= match["start"] and match["end"] <= a["end"] for a in not_built)
        ]
        assert matches == expected, message["id"]
