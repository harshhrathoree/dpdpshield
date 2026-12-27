"""Checks that the message files are balanced, safe to publish, and that the exam is frozen."""

import hashlib
import json
from collections import Counter

from eval.fill_values import STYLES, load_messages

DEV = load_messages("eval/messages_dev.jsonl")  # practice
TEST = load_messages("eval/messages_test.jsonl")  # exam

# The fingerprint of the finished exam: every message and every answer.
# If this test fails, the exam changed. Undo the change. Don't update the
# fingerprint, because old and new scores could no longer be compared.
EXAM_FINGERPRINT = "e9787cdfa838857967ecee664b107287d54249d68e8cb52eb3209df0bc21c866"


def fingerprint(messages):
    return hashlib.sha256(json.dumps(messages, sort_keys=True).encode()).hexdigest()


def split_by_language(messages):
    english = [m for m in messages if m["lang"] == "english"]
    hinglish_and_hindi = [m for m in messages if m["lang"] in ("hinglish", "hindi")]
    assert len(english) + len(hinglish_and_hindi) == len(messages)
    return hinglish_and_hindi, english


def count_types(messages):
    return Counter(answer["type"] for m in messages for answer in m["answers"])


def test_exam_is_frozen():
    assert fingerprint(TEST) == EXAM_FINGERPRINT


def test_practice_set_is_balanced():
    hinglish_and_hindi, english = split_by_language(DEV)
    assert len(hinglish_and_hindi) == 60
    assert len(english) == 15
    assert min(count_types(DEV)[t] for t in STYLES) >= 10
    assert sum(not m["answers"] for m in DEV) >= 15


def test_exam_is_balanced():
    hinglish_and_hindi, english = split_by_language(TEST)
    assert len(hinglish_and_hindi) == 300
    assert len(english) == 60
    assert min(count_types(hinglish_and_hindi)[t] for t in STYLES) >= 50
    assert min(count_types(english)[t] for t in STYLES) >= 10
    assert sum(not m["answers"] for m in hinglish_and_hindi) >= 50
    assert sum(not m["answers"] for m in english) >= 10


def test_no_message_is_repeated_or_shared():
    # A practice message in the exam would be like seeing a question in advance.
    texts = [m["text"] for m in DEV + TEST]
    assert len(texts) == len(set(texts))


def test_emails_use_the_reserved_example_domain():
    # example.com is reserved for examples, so it can't be a real person's address.
    for message in DEV + TEST:
        text = message["text"]
        for answer in message["answers"]:
            text = text.replace(answer["value"], "")
        for word in text.split():
            if "@" in word and not word.startswith("@"):  # "@name" is a social media handle
                assert "@example.com" in word, message["id"]
