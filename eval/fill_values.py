"""Turns message templates into messages with fake PII, plus an answer key.

Template:  mera adhar {AADHAAR:spaced} hai
AADHAAR is the type of PII. "spaced" is the style: how the person typed it.
Without a style, as in {PAN}, the value is written plainly.

Every value is random and made up.
"""

import json
import random
import re
import string
import sys

from shield.checksum import find_last_digit

# Which styles make sense for each type.
STYLES = {
    "AADHAAR": {"plain", "spaced", "dashed", "messy", "hindi", "typo"},
    "PAN": {"plain", "spaced", "lower"},
    "PHONE": {"plain", "spaced", "dashed", "messy", "hindi"},
    "UPI": {"plain", "spaced", "phone"},
    "ACCOUNT": {"plain", "spaced", "dashed", "messy", "hindi"},
    "IFSC": {"plain", "spaced", "lower"},
}

# How many characters go in each group when a value is spaced or dashed.
GROUPS = {
    "AADHAAR": [4, 4, 4],
    "PAN": [5, 4, 1],
    "PHONE": [5, 5],
    "ACCOUNT": [4, 4, 4, 4],
    "IFSC": [4, 7],
}

NAMES = ["rahul", "priya", "amit", "neha", "sunita", "imran", "deepak", "kavita"]
UPI_HANDLES = ["okaxis", "oksbi", "okhdfcbank", "okicici", "ybl", "ibl", "paytm", "upi"]
BANK_CODES = ["SBIN", "HDFC", "ICIC", "UTIB", "PUNB", "KKBK", "BARB", "CNRB"]

HINDI_DIGITS = str.maketrans("0123456789", "०१२३४५६७८९")

# Finds {TYPE} or {TYPE:style}.
PLACEHOLDER = re.compile(r"\{([A-Z]+)(?::([a-z]+))?\}")


def random_digits(rng, count):
    return "".join(rng.choices(string.digits, k=count))


def random_letters(rng, count):
    return "".join(rng.choices(string.ascii_uppercase, k=count))


def make_plain_value(pii_type, rng):
    """Makes one fake value, written the official way."""
    if pii_type == "AADHAAR":
        first_11 = rng.choice("23456789") + random_digits(rng, 10)
        return first_11 + find_last_digit(first_11)
    if pii_type == "PAN":
        # The 4th letter is the holder type. P (a person) is by far the most common here.
        holder = rng.choice("PPPPPPCHFT")
        return random_letters(rng, 3) + holder + random_letters(rng, 1) + random_digits(rng, 4) + random_letters(rng, 1)
    if pii_type == "PHONE":
        return rng.choice("6789") + random_digits(rng, 9)
    if pii_type == "UPI":
        return rng.choice(NAMES) + random_digits(rng, 2) + "@" + rng.choice(UPI_HANDLES)
    if pii_type == "ACCOUNT":
        # Banks use different lengths.
        return rng.choice("123456789") + random_digits(rng, rng.choice([10, 11, 13, 14, 15]))
    if pii_type == "IFSC":
        return rng.choice(BANK_CODES) + "0" + random_digits(rng, 6)


def split_into_groups(value, sizes):
    """Cuts a value into pieces: 234567890124 with [4, 4, 4] gives 2345, 6789, 0124."""
    groups = []
    for size in sizes:
        if value:
            groups.append(value[:size])
            value = value[size:]
    return groups


def make_value(pii_type, style, rng):
    """Makes one fake value, typed in the given style."""
    if style not in STYLES.get(pii_type, set()):
        raise ValueError(f"Unknown placeholder: {pii_type}:{style}")

    value = make_plain_value(pii_type, rng)

    if style == "spaced" and pii_type == "UPI":
        return value.replace("@", " @ ")
    if style == "phone":  # a UPI ID made from a phone number, such as 98...@ybl
        return make_plain_value("PHONE", rng) + "@" + rng.choice(UPI_HANDLES)
    if style == "spaced":
        return " ".join(split_into_groups(value, GROUPS[pii_type]))
    if style == "dashed":
        return "-".join(split_into_groups(value, GROUPS[pii_type]))
    if style == "messy":  # uneven groups, such as 98 765 4321 0
        sizes = [rng.randint(2, 5) for _ in value]
        return " ".join(split_into_groups(value, sizes))
    if style == "lower":
        return value.lower()
    if style == "hindi":
        return value.translate(HINDI_DIGITS)
    if style == "typo":  # a wrong last digit, so the checksum fails
        wrong_digits = string.digits.replace(value[-1], "")
        return value[:-1] + rng.choice(wrong_digits)
    return value


def fill(template, message_id):
    """Returns the finished message and its answer key.

    Each answer gives the type, the value, and where it is: text[start:end].
    """
    # The ID decides the random values, so the same message is always the same,
    # and changing one message never changes the others.
    rng = random.Random(f"dpdp-shield {message_id}")

    text = ""
    answers = []
    copied_up_to = 0
    for match in PLACEHOLDER.finditer(template):
        text += template[copied_up_to : match.start()]
        pii_type = match.group(1)
        value = make_value(pii_type, match.group(2) or "plain", rng)
        answers.append(
            {"type": pii_type, "value": value, "start": len(text), "end": len(text) + len(value)}
        )
        text += value
        copied_up_to = match.end()
    text += template[copied_up_to:]

    # A leftover bracket means a mistyped placeholder, such as {pan}.
    if "{" in text or "}" in text:
        raise ValueError(f"Mistyped placeholder in message {message_id}")
    return text, answers


def load_messages(path):
    """Reads a file with one message per line:

    {"id": "dev-001", "lang": "hinglish", "template": "..."}
    """
    messages = []
    seen_ids = set()
    with open(path, encoding="utf-8") as file:
        for line in file:
            row = json.loads(line)
            # Two messages with the same ID would get the same "random" values.
            if row["id"] in seen_ids:
                raise ValueError(f"Repeated message ID: {row['id']}")
            seen_ids.add(row["id"])
            text, answers = fill(row["template"], row["id"])
            messages.append(
                {"id": row["id"], "lang": row["lang"], "text": text, "answers": answers}
            )
    return messages


# Prints a file of messages for a person to read:
# uv run python -m eval.fill_values eval/messages_dev.jsonl
if __name__ == "__main__":
    for message in load_messages(sys.argv[1]):
        types = ", ".join(answer["type"] for answer in message["answers"])
        print(f"{message['id']} [{message['lang']}] {message['text']}")
        print(f"    -> {types or 'nothing to mask'}")
