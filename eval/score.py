"""Compares the detector with the answer key, and prints a score.

uv run python -m eval.score eval/messages_dev.jsonl

Don't run this on eval/messages_test.jsonl before Phase 6. That is the exam.
"""

import sys

from eval.fill_values import load_messages
from shield.detectors import find_pii

TYPES = ["AADHAAR", "PAN", "PHONE", "UPI", "ACCOUNT", "IFSC"]


def is_hidden(answer, matches):
    """Says whether every letter and digit of the answer is inside some match.

    The type doesn't matter here: an account labelled as a phone number is a wrong
    label, but nothing leaks.
    """
    covered = set()
    for match in matches:
        covered.update(range(match["start"], match["end"]))
    return all(
        answer["start"] + i in covered
        for i, character in enumerate(answer["value"])
        if character.isalnum()
    )


def score(messages):
    """Counts the results for each type.

    values:   how many are in the answer key
    correct:  found with the right type, in exactly the right place
    hidden:   nothing of the value stays visible, even if the label is wrong
    matches:  everything the detector reported, right or wrong
    """
    counts = {t: {"values": 0, "correct": 0, "hidden": 0, "matches": 0} for t in TYPES}
    for message in messages:
        matches = find_pii(message["text"])
        for match in matches:
            counts[match["type"]]["matches"] += 1
        for answer in message["answers"]:
            count = counts[answer["type"]]
            count["values"] += 1
            count["correct"] += answer in matches
            count["hidden"] += is_hidden(answer, matches)
    return counts


def percent(part, whole):
    return f"{100 * part / whole:.1f}%" if whole else "-"


def print_table(title, messages):
    print(f"\n{title}: {len(messages)} messages")
    print(f"{'type':<9}{'values':>7}{'hidden':>9}{'recall':>9}{'precision':>11}")
    for pii_type, count in score(messages).items():
        print(
            f"{pii_type:<9}{count['values']:>7}"
            f"{percent(count['hidden'], count['values']):>9}"
            f"{percent(count['correct'], count['values']):>9}"
            f"{percent(count['correct'], count['matches']):>11}"
        )


if __name__ == "__main__":
    all_messages = load_messages(sys.argv[1])
    english = [m for m in all_messages if m["lang"] == "english"]
    hinglish_and_hindi = [m for m in all_messages if m["lang"] != "english"]
    print_table("Hinglish and Hindi", hinglish_and_hindi)
    print_table("English", english)
