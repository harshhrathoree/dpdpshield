"""Checks what the detector finds and what it leaves alone.

All values are made up, except one public code of a Reserve Bank branch.
"""

import time

import pytest

from eval.fill_values import load_messages
from shield.detectors import find_pii


def found(text):
    return [(match["type"], match["value"]) for match in find_pii(text)]


@pytest.mark.parametrize(
    "text, value",
    [
        ("mera pan ABCPK1234F hai", "ABCPK1234F"),
        ("mera pan abcpk1234f hai", "abcpk1234f"),
        ("pan ABCPK 1234 F hai", "ABCPK 1234 F"),
        ("kyc ABCPK-1234-F hai", "ABCPK-1234-F"),
        ("PAN:ABCPK1234F,naam galat hai", "ABCPK1234F"),
        # Other text touching the value.
        ("panABCPK1234Fhai", "ABCPK1234F"),
        ("मेरा पैनABCPK1234Fहै", "ABCPK1234F"),
        ("पैनABCPK 1234 Fहै", "ABCPK 1234 F"),
        ("pan ABCPK१२३४F hai", "ABCPK१२३४F"),
        ("kyc abcpk१२३४f hai", "abcpk१२३४f"),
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
        ("kyc 2345.6789.0124 hai", "2345.6789.0124"),
        ("kyc २३४५६७८९०१२४ hai", "२३४५६७८९०१२४"),
        ("no234567890124hai", "234567890124"),
        # Other numbers next to it.
        ("otp 4829 2345 6789 0124", "2345 6789 0124"),
        ("aadhar otp 4829 2345 6789 0124", "2345 6789 0124"),
    ],
)
def test_finds_aadhaar_that_passes_the_checksum(text, value):
    assert found(text) == [("AADHAAR", value)]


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
        "aadhar 12345678901",  # 11 digits, but an Aadhaar never starts with 1
        "aadhar 23456789012345",  # 14 digits
        "aadhar wala number +97150123456",  # a phone number from another country
        "tracking id 23456789012",  # 11 digits and no Aadhaar word
        "aadhar bhej diya. 2345. 6789 0123 baje",  # a dot and a space end a sentence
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
        ("call 98765.43210 pe", "98765.43210"),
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


@pytest.mark.parametrize(
    "text, value",
    [
        ("paise rahul92@okaxis pe bhejo", "rahul92@okaxis"),
        ("RAHUL92@OKAXIS", "RAHUL92@OKAXIS"),
        ("id rahul.k-9_2@ybl hai", "rahul.k-9_2@ybl"),
        ("id rahul92 @ ybl hai", "rahul92 @ ybl"),
        ("id rahul92@ ybl hai", "rahul92@ ybl"),
        ("id rahul92 @ybl hai", "rahul92 @ybl"),
        ("id r.k9 @ybl hai", "r.k9 @ybl"),
        # Text touching it.
        ("upi:rahul92@okaxis,jaldi", "rahul92@okaxis"),
        ("bhejo ...rahul92@okaxis", "rahul92@okaxis"),
        ("आईडीrahul92@okaxisपर", "rahul92@okaxis"),
        ("rahul92@okaxis. ho gya", "rahul92@okaxis"),
        ("rahul92@okaxis.ho gya", "rahul92@okaxis"),
        ("rahul92@okaxis-mera", "rahul92@okaxis"),
        # A handle that is not on our list.
        ("rahul92@newbank pe bhejo", "rahul92@newbank"),
        ("rahul92@newbank. ho gya", "rahul92@newbank"),
    ],
)
def test_finds_upi_ids(text, value):
    assert found(text) == [("UPI", value)]


# The handles of Google Pay, PhonePe, Paytm, BHIM and Amazon Pay, written out here so
# that the test fails if one disappears from the detector's list.
@pytest.mark.parametrize(
    "handle",
    "okaxis okhdfcbank okicici oksbi axl ibl ybl paytm ptaxis pthdfc ptsbi ptyes upi "
    "apl rapl yapl".split(),
)
def test_finds_common_handles_with_spaces(handle):
    assert found(f"rahul92 @ {handle}") == [("UPI", f"rahul92 @ {handle}")]


@pytest.mark.parametrize("value", ["9876543210@ybl", "९८७६५४३२१०@ybl"])
def test_finds_upi_id_made_from_a_phone_number(value):
    assert found(f"refund {value} pe") == [("UPI", value)]


@pytest.mark.parametrize(
    "text",
    [
        "neha@example.com",
        "neha.k@mail.example.com",
        "neha@mail-example.com",
        "help@paytm.com",
        "care@sbi.co.in",
        "help@sbi.bank.in",
        "@paytm mera paisa wapas karo",
        "follow @paytm",
        "order 45821 @paytm mera paisa do",
        "rahul92 @newbank",
        "rahul92 @paytmcare",
        "meeting @ office",
        "10kg @ paytmmall",
        "2kg@rs 50",
        "2kg@rs500",
    ],
)
def test_leaves_text_that_is_not_a_upi_id(text):
    assert found(text) == []


# These numbers fail the Aadhaar checksum and don't have the shape of a mobile number.
@pytest.mark.parametrize(
    "text, value",
    [
        ("account no 12345678901 me", "12345678901"),
        ("a/c 1234 5678 9012 3456 me", "1234 5678 9012 3456"),
        ("a/c 1234-5678-9012-345 me", "1234-5678-9012-345"),
        ("a/c 1234 - 5678 - 9012 me", "1234 - 5678 - 9012"),
        ("a/c 12 345 67890 12 34 me", "12 345 67890 12 34"),
        ("खाता १२३४५६७८९०१ में", "१२३४५६७८९०१"),
        ("12345678901 mera khata hai", "12345678901"),
        ("acc12345678901me", "12345678901"),
        # The shortest and the longest.
        ("a/c 123456789", "123456789"),
        ("a/c 123456789012345678", "123456789012345678"),
        # Another number next to it stays out when the account is in one piece.
        ("a/c 12345678901 500 rs", "12345678901"),
        ("a/c 500 12345678901 rs", "12345678901"),
        ("a/c 500 123456789 rs", "123456789"),
    ],
)
def test_finds_account_near_an_account_word(text, value):
    assert found(text) == [("ACCOUNT", value)]


@pytest.mark.parametrize(
    "word",
    "account Accounts A/C ac acc acct acnt accnt khata khaata khate खाता खाते अकाउंट ifsc".split(),
)
def test_every_account_word_works_before_and_after(word):
    assert found(f"{word} 12345678901") == [("ACCOUNT", "12345678901")]
    assert found(f"12345678901 {word}") == [("ACCOUNT", "12345678901")]


def test_finds_account_next_to_an_ifsc_without_an_account_word():
    assert found("12345678901 SBIN0123456 isme bhejo") == [
        ("ACCOUNT", "12345678901"),
        ("IFSC", "SBIN0123456"),
    ]
    # The digits at the end of the IFSC don't join the account.
    assert found("SBIN0123456 1234 5678 9012 3456") == [
        ("IFSC", "SBIN0123456"),
        ("ACCOUNT", "1234 5678 9012 3456"),
    ]


@pytest.mark.parametrize(
    "text",
    [
        "tracking id 12345678901",  # no clue
        "transaction id 412908837465 fail, paisa kat gya",
        "back 12345678901",  # "ac" inside another word
        "mac 12345678901",
        "accept 12345678901",
        "act 12345678901",
        "account 12345678",  # 8 digits
        "account 1234 5678",
        "account 1234567890123456789",  # 19 digits
        "account " + "x" * 50 + " 12345678901",  # the word is too far
        "12345678901 " + "x" * 50 + " account",
    ],
)
def test_leaves_numbers_that_are_not_accounts(text):
    assert found(text) == []


def test_phone_number_with_plus_91_is_not_an_account():
    assert found("account ka mobile +91 98765 43210") == [("PHONE", "98765 43210")]
    assert found("account ka mobile +919876543210") == [("PHONE", "9876543210")]


@pytest.mark.parametrize("digits", ["23456789012", "2345678901240", "२३४५६७८९०१२"])
def test_finds_aadhaar_with_a_digit_missing_or_added(digits):
    assert found(f"mera aadhar {digits} hai") == [("AADHAAR", digits)]


@pytest.mark.parametrize("value", ["abcpk 1234 f", "Abcpk 1234 F", "abcpk-1234-f", "abcpk 1234f"])
def test_finds_pan_in_small_letters_with_gaps_near_the_word(value):
    for text in (f"pan {value} hai", f"{value} mera PAN hai", f"पैन {value} है"):
        assert found(text) == [("PAN", value)]


@pytest.mark.parametrize(
    "text",
    [
        "abcpk 1234 f",  # no word
        "japan abcpk 1234 f",  # "pan" inside another word
        "panvel abcpk 1234 f",
        "pan card " + "x" * 50 + " abcpk 1234 f",  # the word is too far
        "pan ka approach 2026 k",  # part of a longer word
        "pan march 2026 ke baad",
        "pan april 2026 k baad",  # i is not a kind of PAN holder
    ],
)
def test_leaves_small_letters_with_gaps_that_are_not_a_pan(text):
    assert found(text) == []


def test_finds_two_aadhaar_numbers_side_by_side():
    text = "2345 6789 0124 2345 6789 0124"
    assert [(m["start"], m["end"]) for m in find_pii(text)] == [(0, 14), (15, 29)]


@pytest.mark.parametrize(
    "text, expected",
    [
        # The longer match wins.
        ("9876543210@ybl", [("UPI", "9876543210@ybl")]),
        ("kumar1990k@okaxis", [("UPI", "kumar1990k@okaxis")]),
        # The last 12 digits pass the Aadhaar checksum by luck.
        ("a/c 1000 2345 6789 0124", [("ACCOUNT", "1000 2345 6789 0124")]),
        # Ties: the same digits fit two types.
        ("aadhar aur account, 2345 6789 0124", [("AADHAAR", "2345 6789 0124")]),
        ("a/c 2345 6789 0124 me", [("ACCOUNT", "2345 6789 0124")]),
        ("acc check karo ya 98765 43210 pe call", [("PHONE", "98765 43210")]),
        ("aadhar link karo, account 123456789012", [("ACCOUNT", "123456789012")]),
        # Partly shared digits: the leftovers are hidden too, on the right or the left.
        ("amount 85000 98765 43210", [("PHONE", "85000 98765 43210")]),
        ("kyc 2345 6789 0124 15 din", [("AADHAAR", "2345 6789 0124 15")]),
        ("98765 43210@ybl", [("PHONE", "98765 43210@ybl")]),
        ("aadhar 1500 2345 6789 0123", [("AADHAAR", "1500 2345 6789 0123")]),
        ("98765 43210 @ okaxis", [("UPI", "98765 43210 @ okaxis")]),
        # Two losers share the leftover 63210. Only one winner may take it.
        (
            "9 2345 98765 63210 98765  @ ybl",
            [("PHONE", "9 2345 98765 63210"), ("UPI", "98765  @ ybl")],
        ),
    ],
)
def test_settles_overlapping_matches(text, expected):
    assert found(text) == expected


def test_says_exactly_where_each_value_is_in_order():
    text = "pan ABCPK1234F, kyc 234567890124, wife ka pan XYZPK5678L"
    matches = find_pii(text)
    assert [match["type"] for match in matches] == ["PAN", "AADHAAR", "PAN"]
    for match in matches:
        assert text[match["start"] : match["end"]] == match["value"]


@pytest.mark.parametrize("piece", ["a", "a.", "a@", "a @ ", "9 ", "9876 ", "ABCP ", ".", "a/c 1234 5678 9 ", "98765 63210 ", "a1 @", "pan abcpk 1234 f "])
def test_long_awkward_messages_are_quick(piece):
    # A badly written pattern can take very long on text like this and freeze the server.
    # It normally takes well under a second. The limit is loose, for slow computers.
    text = (piece * 20_000)[:20_000]
    started = time.perf_counter()
    find_pii(text)
    assert time.perf_counter() - started < 5


def test_practice_messages_match_the_answer_key():
    # Every value found, in the right place, and nothing else. Never use the exam here.
    for message in load_messages("eval/messages_dev.jsonl"):
        assert find_pii(message["text"]) == message["answers"], message["id"]


@pytest.mark.parametrize(
    "gap", ["\u00a0", "\u2009", "\u202f", "\u200b", "\u2060", "\ufeff", "\u2011", "\u2013", "\u2212"]
)
@pytest.mark.parametrize(
    "parts, pii_type",
    [(["98765", "43210"], "PHONE"), (["ABCPK", "1234F"], "PAN"), (["2345", "6789", "0124"], "AADHAAR")],
)
def test_odd_spaces_and_dashes_are_found(gap, parts, pii_type):
    value = gap.join(parts)
    # The value keeps its odd characters, so that restoring gives back the same text.
    assert find_pii(f"dekho {value} hai") == [
        {"type": pii_type, "start": 6, "end": 6 + len(value), "value": value}
    ]
