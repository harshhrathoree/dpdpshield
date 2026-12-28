"""Checks that PII is swapped for labels. All values are made up."""

import pytest

from eval.fill_values import load_messages
from shield.masking import mask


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


def test_no_practice_value_stays_visible():
    # Never use the exam here.
    for message in load_messages("eval/messages_dev.jsonl"):
        [masked], values = mask([message["text"]])
        for answer in message["answers"]:
            assert answer["value"] not in masked, message["id"]
        assert set(values.values()) == {answer["value"] for answer in message["answers"]}
