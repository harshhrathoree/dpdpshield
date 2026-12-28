"""Checks that PII is swapped for labels and put back. All values are made up."""

import pytest

from eval.fill_values import load_messages
from shield.masking import mask, restore


def test_masks_the_example_from_the_readme():
    text = (
        "bhai mera loan atka hai, aadhar 2345 6789 0124, "
        "PAN ABCPK1234F, paisa rahul92@okaxis pe bhejna"
    )
    masked, values = mask([text])
    assert masked == [
        "bhai mera loan atka hai, aadhar [AADHAAR_1], PAN [PAN_1], paisa [UPI_1] pe bhejna"
    ]
    assert values == {
        "[AADHAAR_1]": "2345 6789 0124",
        "[PAN_1]": "ABCPK1234F",
        "[UPI_1]": "rahul92@okaxis",
    }


def test_text_without_pii_is_unchanged():
    assert mask(["order 45821 kab aayega", ""]) == (["order 45821 kab aayega", ""], {})


def test_same_value_gets_the_same_label_in_every_text():
    masked, values = mask(["pan ABCPK1234F", "ABCPK1234F galat hai, sahi XYZPK5678L hai"])
    assert masked == ["pan [PAN_1]", "[PAN_1] galat hai, sahi [PAN_2] hai"]
    assert values == {"[PAN_1]": "ABCPK1234F", "[PAN_2]": "XYZPK5678L"}


def test_two_requests_share_nothing():
    mask(["pan ABCPK1234F"])
    assert mask(["pan XYZPK5678L"]) == (["pan [PAN_1]"], {"[PAN_1]": "XYZPK5678L"})


# One value of each type.
EXAMPLES = {
    "AADHAAR": "2345 6789 0124",
    "PAN": "ABCPK1234F",
    "IFSC": "SBIN0123456",
    "PHONE": "9876543210",
    "UPI": "rahul92@okaxis",
    "ACCOUNT": "a/c 12345678901",
}


@pytest.mark.parametrize("pii_type", EXAMPLES)
def test_label_typed_by_the_user_is_not_reused(pii_type):
    masked, values = mask([EXAMPLES[pii_type], f"[{pii_type}_1] kya hota hai?"])
    assert masked[0].endswith(f"[{pii_type}_2]")
    assert masked[1] == f"[{pii_type}_1] kya hota hai?"
    assert list(values) == [f"[{pii_type}_2]"]


def test_label_typed_in_another_form_is_not_reused_either():
    masked, values = mask(["ABCPK1234F", "[pan 1] kya hai?"])
    assert masked == ["[PAN_2]", "[pan 1] kya hai?"]
    assert restore("[pan 1] ek label hai", values) == "[pan 1] ek label hai"


VALUES = {"[PAN_1]": "ABCPK1234F", "[PAN_10]": "XYZPK5678L", "[PHONE_1]": "98765 43210"}


@pytest.mark.parametrize(
    "reply, expected",
    [
        ("Aapka PAN [PAN_1] mil gaya.", "Aapka PAN ABCPK1234F mil gaya."),
        ("[PAN_1], [PHONE_1], [PAN_1]", "ABCPK1234F, 98765 43210, ABCPK1234F"),
        ("[PAN_10] aur [PAN_1]", "XYZPK5678L aur ABCPK1234F"),
        # Copied slightly wrong by the LLM.
        ("[pan_1] [PAN 1] [PAN-1] [Pan_01]", " ".join(["ABCPK1234F"] * 4)),
        ("**PAN_1** aur PAN_10.", "**ABCPK1234F** aur XYZPK5678L."),
        ("PAN_1है", "ABCPK1234Fहै"),
        # Not our labels.
        ("[PAN_2] [NAME_1] [UPI_1]", "[PAN_2] [NAME_1] [UPI_1]"),
        ("PAN 1 copy bhejo", "PAN 1 copy bhejo"),
        ("MYPAN_1 my_pan_1", "MYPAN_1 my_pan_1"),
        ("[PAN_" + "9" * 5000 + "]", "[PAN_" + "9" * 5000 + "]"),
        ("No labels here.", "No labels here."),
        ("", ""),
    ],
)
def test_restores_labels_in_a_reply(reply, expected):
    assert restore(reply, VALUES) == expected


def test_a_restored_value_is_not_searched_for_labels():
    assert restore("[UPI_1]", {"[UPI_1]": "PAN_1@okaxis", "[PAN_1]": "ABCPK1234F"}) == "PAN_1@okaxis"


def test_masking_and_restoring_gives_back_every_practice_message():
    texts = [message["text"] for message in load_messages("eval/messages_dev.jsonl")]
    masked, values = mask(texts)
    assert masked != texts
    assert [restore(text, values) for text in masked] == texts


def test_no_practice_value_stays_visible():
    # Never use the exam here.
    for message in load_messages("eval/messages_dev.jsonl"):
        [masked], values = mask([message["text"]])
        for answer in message["answers"]:
            assert answer["value"] not in masked, message["id"]
        assert set(values.values()) == {answer["value"] for answer in message["answers"]}


@pytest.mark.parametrize(
    "texts, expected",
    [
        # The clue may come later, and the spacing may differ.
        (["12345678901 galat hai", "a/c 12345678901"], ["[ACCOUNT_1] galat hai", "a/c [ACCOUNT_1]"]),
        (["a/c 12345678901", "1234-5678 901 galat"], ["a/c [ACCOUNT_1]", "[ACCOUNT_2] galat"]),
        (["a/c 1234 5678 901", "12345678901."], ["a/c [ACCOUNT_1]", "[ACCOUNT_2]."]),
        (["pan abcpk 1234 f", "ABCPK 1234f galat"], ["pan [PAN_1]", "[PAN_2] galat"]),
        (["aadhar 23456789012", "23456789012 sahi hai"], ["aadhar [AADHAAR_1]", "[AADHAAR_1] sahi hai"]),
        (["a/c 12345678901", "12345.678901 galat"], ["a/c [ACCOUNT_1]", "[ACCOUNT_2] galat"]),
        (["a/c 12345678901", "12345\u00a0678901 galat"], ["a/c [ACCOUNT_1]", "[ACCOUNT_2] galat"]),
        (["a/c 12345\u00a0678901", "12345678901 galat"], ["a/c [ACCOUNT_1]", "[ACCOUNT_2] galat"]),
        (["a/c 111111111", "1111111111 galat"], ["a/c [ACCOUNT_1]", "[ACCOUNT_2] galat"]),
        (["neha@ybl", "neha @ybl galat"], ["[UPI_1]", "[UPI_2] galat"]),
        # Letters before the number must not shift the place we hide. A Turkish capital I
        # becomes two characters in small letters.
        (["a/c 12345678901", "\u0130\u0130 - 12345678901 ok"], ["a/c [ACCOUNT_1]", "\u0130\u0130 - [ACCOUNT_1] ok"]),
        # Twice in one text, and far from the clue.
        (["a/c 12345678901" + " x" * 60 + " 12345678901"], ["a/c [ACCOUNT_1]" + " x" * 60 + " [ACCOUNT_1]"]),
        # Other numbers stay.
        (["a/c 12345678901", "order 12345678902"], ["a/c [ACCOUNT_1]", "order 12345678902"]),
    ],
)
def test_known_value_is_hidden_without_a_clue(texts, expected):
    masked, values = mask(texts)
    assert masked == expected
    assert [restore(text, values) for text in masked] == texts


def test_whole_number_is_hidden_when_a_known_value_is_part_of_it():
    # The 10 digits of the second number are already a match, so nothing is found twice.
    masked, _ = mask(["a/c 987654321", "9876543210 pe call karo"])
    assert masked == ["a/c [ACCOUNT_1]", "[PHONE_1] pe call karo"]
