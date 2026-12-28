"""Finds Indian PII in a message and says exactly where it is.

PAN and IFSC have a shape that few other things share, so a pattern is enough.
Their patterns have two parts:

1. Joined: ABCPK1234F. Capitals or small letters, and other text may touch it,
   because people forget spaces ("panABCPK1234F hai").
2. Spaced: ABCPK 1234 F. Capitals only, and it must stand alone. Otherwise
   ordinary words would match, such as "total 5000 h" ("the total is 5000").

Aadhaar is only 12 digits, like many order numbers, so it needs a second check:
the checksum, or the word "aadhaar" close by.
"""

import re

from shield.checksum import is_valid_aadhaar

# re.VERBOSE lets us put spaces and comments inside a pattern.
# (?i: ... ) means "ignore capitals or small letters in here".
# [ -]? means "a space, a dash, or nothing".
# (?<![A-Za-z0-9]) means "no letter or digit just before", and
# (?![A-Za-z0-9]) means "no letter or digit just after".

# A PAN is 5 letters, 4 digits, 1 letter. The 4th letter says who holds it, such as
# P for a person or C for a company. Only these ten letters are used.
PAN = re.compile(
    r"""
    (?i: [A-Z]{3} [ABCFGHJLPT] [A-Z] \d{4} [A-Z] )
    |
    (?<![A-Za-z0-9])
    [A-Z]{3} [ABCFGHJLPT] [A-Z] [ -]? \d{4} [ -]? [A-Z]
    (?![A-Za-z0-9])
    """,
    re.VERBOSE,
)

# An IFSC is 4 letters for the bank, a zero, then 6 letters or digits for the branch.
# (?!\d) means "no digit just after". Without it, "call09309129256" would match,
# although that is a phone number.
IFSC = re.compile(
    r"""
    (?i: [A-Z]{4} 0 [A-Z\d]{6} ) (?!\d)
    |
    (?<![A-Za-z0-9])
    [A-Z]{4} [ -]? 0 [A-Z\d]{6}
    (?![A-Za-z0-9])
    """,
    re.VERBOSE,
)

PATTERNS = {"PAN": PAN, "IFSC": IFSC}

# 12 digits, with up to 3 spaces or dashes between them ("2345 - 6789 - 0124").
# No digit may touch either end, and no "+" may come first: +91 98765 43210 has
# 12 digits too, but it is a phone number.
# (?= ... ) looks ahead without moving on, so we also get numbers that overlap.
# We need them all: in "otp 4829 2345 6789 0124" the Aadhaar is not the first one.
TWELVE_DIGITS = re.compile(r"(?<![\d+])(?=(\d(?:[ -]{0,3}\d){11})(?!\d))")

# The common spellings: aadhaar, aadhar, adhar, adhaar, adhr and आधार.
AADHAAR_WORD = re.compile(r"a+dh+a*r|आधार", re.IGNORECASE)

# How many characters before and after a number we search for the word.
NEARBY = 50


def find_aadhaar(text):
    """Returns the (start, end) of every Aadhaar number."""
    passing = []
    mistyped = []
    for match in TWELVE_DIGITS.finditer(text):
        start, end = match.span(1)
        digits = re.sub("[ -]", "", match.group(1))
        if is_valid_aadhaar(digits):
            passing.append((start, end))
        # One wrong digit fails the checksum, but the other 11 still say a lot about
        # the person. So we also accept a number with the word "aadhaar" close by.
        elif AADHAAR_WORD.search(text[max(0, start - NEARBY) : end + NEARBY]):
            mistyped.append((start, end))

    # Numbers that pass the checksum choose first, so a wrong guess can't take
    # some of their digits and leave the rest in the message.
    found = []
    used = set()  # positions in the text that already belong to an Aadhaar
    for start, end in passing + mistyped:
        if used.isdisjoint(range(start, end)):
            found.append((start, end))
            used.update(range(start, end))
    return found


def find_pii(text):
    """Returns every match in the order it appears in the text.

    Each match gives the type, the value, and where it is: text[start:end].
    This is the same form as the answer key in eval/, so the two can be compared.
    """
    places = [("AADHAAR", start, end) for start, end in find_aadhaar(text)]
    for pii_type, pattern in PATTERNS.items():
        for match in pattern.finditer(text):
            places.append((pii_type, match.start(), match.end()))

    places.sort(key=lambda place: place[1])  # place[1] is the start
    return [
        {"type": pii_type, "value": text[start:end], "start": start, "end": end}
        for pii_type, start, end in places
    ]
