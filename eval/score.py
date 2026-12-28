"""Compares the detector with the answer key, and prints a score.

uv run python -m eval.score eval/messages_dev.jsonl

eval/messages_test.jsonl is the exam. It was used on 2026-12-28, and docs/TESTING.md has
the result under 6.1. Never tune the detector on it. A new detector needs a new exam.
"""

import json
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


def find_problems(messages):
    """Lists everything that isn't perfect, so that a person can study it."""
    problems = []
    for message in messages:
        matches = find_pii(message["text"])
        for answer in message["answers"]:
            if answer not in matches:
                kind = "wrong label" if is_hidden(answer, matches) else "LEAK"
                problems.append((message["id"], kind, answer["type"], answer["value"]))
        for match in matches:
            if match not in message["answers"]:
                problems.append((message["id"], "false match", match["type"], match["value"]))
    return problems


def group_messages(path):
    """Splits the messages by language, and by author where the file names one."""
    messages = load_messages(path)
    with open(path, encoding="utf-8") as file:
        rows = [json.loads(line) for line in file]
    authors = {row["id"]: row.get("author") for row in rows}
    return {
        "Hinglish and Hindi": [m for m in messages if m["lang"] != "english"],
        "English": [m for m in messages if m["lang"] == "english"],
        "Only Hinglish": [m for m in messages if m["lang"] == "hinglish"],
        "Only Hindi": [m for m in messages if m["lang"] == "hindi"],
        "Written by the AI": [m for m in messages if authors[m["id"]] == "ai"],
        "Written by the owner": [m for m in messages if authors[m["id"]] == "owner"],
    }


if __name__ == "__main__":
    for title, group in group_messages(sys.argv[1]).items():
        if group:
            print_table(title, group)
    print("\nEverything that isn't perfect:")
    for problem in find_problems(load_messages(sys.argv[1])):
        print("  " + " | ".join(problem))
