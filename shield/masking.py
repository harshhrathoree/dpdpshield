"""Swaps PII for labels before the text goes to the LLM, and back again in the reply."""

import re
from collections import Counter
from string import ascii_lowercase, ascii_uppercase

from shield.detectors import find_pii, plain, settle_overlaps

# A label such as [PAN_1]. An LLM may copy it slightly wrong, so we also accept small
# letters, [PAN 1], [PAN-1], and PAN_1 without brackets. "PAN 1" without brackets is
# not a label, because it could be ordinary text. Python can't read a number with
# thousands of digits, so we stop at 6.
TYPES = "AADHAAR|PAN|IFSC|PHONE|UPI|ACCOUNT"
LABEL = re.compile(
    rf"\[({TYPES})[ _-](\d{{1,6}})\] | (?<![A-Z\d_])({TYPES})_(\d{{1,6}})(?!\d)",
    re.VERBOSE | re.IGNORECASE,
)


def correct_form(match):
    """Turns a match of LABEL into the form we use: [pan 1] becomes [PAN_1]."""
    pii_type = match.group(1) or match.group(3)
    number = match.group(2) or match.group(4)
    return f"[{pii_type.upper()}_{int(number)}]"


# Used to compare values: small letters, and no spaces, dashes or dots.
GAPS = " -."
TO_CORE = str.maketrans(ascii_uppercase, ascii_lowercase, GAPS)


def find_everywhere(texts):
    """Returns the matches of each text, including values we only recognised in another one.

    In "mera account 12345678901 hai" the word "account" is the clue. If the next message
    says "12345678901 galat hai", there is no clue, but now we know what the number is.
    """
    found = [find_pii(text) for text in texts]
    known = {
        plain(match["value"]).translate(TO_CORE): match["type"]
        for matches in found
        for match in matches
    }

    result = []
    for text, matches in zip(texts, found, strict=True):
        places = [(match["type"], match["start"], match["end"]) for match in matches]
        result.append(settle_overlaps(text, places + find_repeats(text, known)))
    return result


def find_repeats(text, known):
    """Returns (type, start, end) for every known value, however it is spaced.

    known: {"abcpk1234f": "PAN"}
    """
    text = plain(text)
    core = text.translate(TO_CORE)
    # positions[5] says where the 5th character of "core" is in the text.
    positions = [i for i, character in enumerate(text) if character not in GAPS]
    places = []
    for value, pii_type in known.items():
        at = core.find(value)
        while at != -1:
            places.append((pii_type, positions[at], positions[at + len(value) - 1] + 1))
            # Only one step on: in "1111111111" the value "111111111" is there twice, and
            # with a bigger step the last digit would stay visible.
            at = core.find(value, at + 1)
    return places


def mask(texts):
    """Masks all the texts of one request.

    Returns the masked texts, and a dictionary such as {"[PAN_1]": "ABCPK1234F"}.
    The dictionary holds real PII: keep it in memory only, and never log or save it.
    """
    # Someone may have typed "[PAN_1]" in a message themselves. Using that label too would
    # later put a real value where they only wrote those letters.
    already_typed = {correct_form(match) for text in texts for match in LABEL.finditer(text)}

    values = {}  # label -> real value
    labels = {}  # (type, real value) -> label, so a repeated value gets the same label
    counts = Counter()  # type -> the last number we used
    masked_texts = []
    for text, matches in zip(texts, find_everywhere(texts), strict=True):
        masked = ""
        copied_up_to = 0
        for match in matches:
            key = (match["type"], match["value"])
            if key not in labels:
                label = next_label(match["type"], counts, already_typed)
                labels[key] = label
                values[label] = match["value"]
            masked += text[copied_up_to : match["start"]] + labels[key]
            copied_up_to = match["end"]
        masked_texts.append(masked + text[copied_up_to:])
    return masked_texts, values


def next_label(pii_type, counts, already_typed):
    """Returns the next free label: [PAN_1], then [PAN_2], and so on."""
    while True:
        counts[pii_type] += 1
        label = f"[{pii_type}_{counts[pii_type]}]"
        if label not in already_typed:
            return label


def restore(text, values):
    """Puts the real values back into the LLM's reply. "values" comes from mask()."""

    def real_value(match):
        # A label we never gave out stays as it is.
        return values.get(correct_form(match), match.group())

    # One pass over the text, so a value we just put in is never searched for labels.
    return LABEL.sub(real_value, text)
