"""Finds Indian PII in a message and says exactly where it is.

PAN and IFSC have a shape that few other things share, so a pattern is enough.
Their patterns have two parts:

1. Joined: ABCPK1234F. Capitals or small letters, and other text may touch it,
   because people forget spaces ("panABCPK1234F hai").
2. Spaced: ABCPK 1234 F. Capitals only, and it must stand alone. Otherwise
   ordinary words would match, such as "total 5000 h" ("the total is 5000").

Aadhaar is only 12 digits, like many order numbers, so it needs a second check:
the checksum, or the word "aadhaar" close by.

A mobile number has no checksum. Any 10 digits starting with 6, 7, 8 or 9 count,
except a train ticket number (PNR), which we know from the word before it.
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

# 10 digits starting with 6 to 9. Hindi digits work too.
# A prefix (91, 0091 or 0) may be stuck to the front, as in 919876543210. With a gap,
# as in +91 98765 43210, the search just starts after the gap. Only the 10 digits are
# the value: the prefix says nothing about the person.
MOBILE = re.compile(
    r"""
    (?<!\d)
    (?=
        (?: [9९][1१] | [0०]{2}[9९][1१] | [0०] )?
        ( [6-9६-९] (?: [ -]{0,3}\d ){9} )
        (?!\d)
    )
    """,
    re.VERBOSE,
)

# "pnr", "PNR no. " or "pnr number is " at the very end (\Z) of the text before a number.
# We skip only PNRs. Skipping numbers after "order" too would miss real phone numbers,
# as in "order 9876543210 pe call karke dena".
PNR_JUST_BEFORE = re.compile(r"(?:pnr|पीएनआर)(?:[ .:#-]|number|no|is|नंबर)*\Z", re.IGNORECASE)


def remove_overlaps(spans):
    """Keeps each (start, end), unless it shares characters with an earlier one."""
    kept = []
    used = set()  # positions in the text that are already taken
    for start, end in spans:
        if used.isdisjoint(range(start, end)):
            kept.append((start, end))
            used.update(range(start, end))
    return kept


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
    return remove_overlaps(passing + mistyped)


def find_mobile(text):
    """Returns the (start, end) of every mobile number."""
    spans = []
    for match in MOBILE.finditer(text):
        start, end = match.span(1)
        if not PNR_JUST_BEFORE.search(text[max(0, start - NEARBY) : start]):
            spans.append((start, end))
    return remove_overlaps(spans)


def find_pii(text):
    """Returns every match in the order it appears in the text.

    Each match gives the type, the value, and where it is: text[start:end].
    This is the same form as the answer key in eval/, so the two can be compared.
    """
    places = [("AADHAAR", start, end) for start, end in find_aadhaar(text)]
    places += [("PHONE", start, end) for start, end in find_mobile(text)]
    for pii_type, pattern in PATTERNS.items():
        for match in pattern.finditer(text):
            places.append((pii_type, match.start(), match.end()))

    places.sort(key=lambda place: place[1])  # place[1] is the start
    return [
        {"type": pii_type, "value": text[start:end], "start": start, "end": end}
        for pii_type, start, end in places
    ]
