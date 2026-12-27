"""Checks that the message files are balanced and safe to publish."""

from collections import Counter

from eval.fill_values import STYLES, load_messages

DEV = load_messages("eval/messages_dev.jsonl")


def test_dev_set_has_the_planned_size():
    languages = Counter(message["lang"] for message in DEV)
    assert languages["hinglish"] + languages["hindi"] == 60
    assert languages["english"] == 15
    assert len(DEV) == 75


def test_dev_set_has_enough_of_every_type():
    types = Counter(answer["type"] for message in DEV for answer in message["answers"])
    for pii_type in STYLES:
        assert types[pii_type] >= 10, pii_type


def test_dev_set_has_messages_with_nothing_to_mask():
    assert sum(not message["answers"] for message in DEV) >= 15


def test_no_message_is_repeated():
    texts = [message["text"] for message in DEV]
    assert len(texts) == len(set(texts))


def test_emails_use_the_reserved_example_domain():
    # example.com is reserved for examples, so it can't be a real person's address.
    for message in DEV:
        text = message["text"]
        for answer in message["answers"]:
            text = text.replace(answer["value"], "")
        assert text.count("@") == text.count("@example.com"), message["id"]
