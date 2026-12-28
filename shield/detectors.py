"""Finds Indian PII in a message and says exactly where it is.

Each type has a pattern that describes its shape. Every pattern has two parts:

1. Joined: ABCPK1234F. Capitals or small letters, and other text may touch it,
   because people forget spaces ("panABCPK1234F hai").
2. Spaced: ABCPK 1234 F. Capitals only, and it must stand alone. Otherwise
   ordinary words would match, such as "total 5000 h" ("the total is 5000").
"""

import re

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


def find_pii(text):
    """Returns every match in the order it appears in the text.

    Each match gives the type, the value, and where it is: text[start:end].
    This is the same form as the answer key in eval/, so the two can be compared.
    """
    matches = []
    for pii_type, pattern in PATTERNS.items():
        for match in pattern.finditer(text):
            matches.append(
                {
                    "type": pii_type,
                    "value": match.group(),
                    "start": match.start(),
                    "end": match.end(),
                }
            )
    return sorted(matches, key=lambda match: match["start"])
