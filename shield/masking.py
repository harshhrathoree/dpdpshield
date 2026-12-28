"""Swaps PII for labels before the text goes to the LLM."""

import re
from collections import Counter

from shield.detectors import find_pii

LABEL = re.compile(r"\[(?:AADHAAR|PAN|IFSC|PHONE|UPI|ACCOUNT)_\d+\]")


def mask(texts):
    """Masks all the texts of one request.

    Returns the masked texts, and a dictionary such as {"[PAN_1]": "ABCPK1234F"}.
    The dictionary holds real PII: keep it in memory only, and never log or save it.
    """
    # Someone may have typed "[PAN_1]" in a message themselves. Using that label too would
    # later put a real value where they only wrote those letters.
    already_typed = {label for text in texts for label in LABEL.findall(text)}

    values = {}  # label -> real value
    labels = {}  # (type, real value) -> label, so a repeated value gets the same label
    counts = Counter()  # type -> the last number we used
    masked_texts = []
    for text in texts:
        masked = ""
        copied_up_to = 0
        for match in find_pii(text):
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
