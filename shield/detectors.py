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

A UPI ID looks like an email without the ".com". Its handle, the part after the @,
names a bank or app. We know many handles, but new ones keep appearing.

A bank account number has no checksum and no fixed length. Only a clue close by
tells us what it is: a word such as "a/c" or "khata", or an IFSC.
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

# 12 digits, with up to 3 spaces or dashes between them ("2345 - 6789 - 0124").
# No digit may touch either end, and no "+" may come first: +91 98765 43210 has
# 12 digits too, but it is a phone number.
# (?= ... ) looks ahead without moving on, so we also get numbers that overlap.
# We need them all: in "otp 4829 2345 6789 0124" the Aadhaar is not the first one.
TWELVE_DIGITS = re.compile(r"(?<![\d+])(?=(\d(?:[ -]{0,3}\d){11})(?!\d))")

# The common spellings: aadhaar, aadhar, adhar, adhaar, adhr and आधार.
AADHAAR_WORD = re.compile(r"a+dh+a*r|आधार", re.IGNORECASE)

# How many characters before and after a number we search for a clue.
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

# Handles listed on Wikipedia, "List of Unified Payments Interface applications",
# read on 2026-12-28. The official list may have more.
KNOWN_HANDLES = """
    abfspay allbank apl aubank axisbank axl bandhan barodampay boi cnrb csbpay dbs dlb
    federal fifederal freecharge hdfcbank hfaxis hsbc ibl icici idbi indianbank indie
    indus inhdfc kbl kotak okaxis okhdfcbank okicici oksbi oneyes paytm pnb ptaxis pthdfc
    ptsbi ptyes rapl sbi seyes superyes uco unionbank upi yapl ybl yescred yesfam yesg
    yespop yestp
""".split()

# The name before the @ can have letters, digits, dots, dashes and underscores.
# Then we accept one of two things:
# 1. A known handle, joined or with spaces: "kavita49 @ ybl". It may not be the start of
#    an email or web address, such as help@paytm.com. We don't accept "follow @paytm",
#    with a space only before the @, because that is a social media name.
# 2. Any other word of 3 or more letters, but only joined, and with no dot and letter
#    after it, because neha@example.com is an email.
UPI = re.compile(
    rf"""
    (?<![\dA-Z._-]) [._-]*
    (
        [\dA-Z] [\dA-Z._-]*
        (?:
            (?: @[ ]{{0,3}} | [ ]{{1,3}}@[ ]{{1,3}} )
            (?: {"|".join(KNOWN_HANDLES)} )
            (?! [\dA-Z] | \.(?:com|co|in|org|net|bank)\b )
            |
            @[A-Z]{{3,}} (?! [\dA-Z-] | \.[A-Z] )
        )
    )
    """,
    re.VERBOSE | re.IGNORECASE,
)

# 9 to 18 digits in one piece, or smaller groups with up to 3 spaces or dashes between
# them. For groups, find_account checks that there are at least 9 digits in all.
# No "+" may come first, because +91 starts a phone number.
ACCOUNT_DIGITS = re.compile(
    r"""
    (?<![\d+])
    (?:
        \d{9,18} (?!\d)
        |
        \d{1,8} (?!\d) (?: [ -]{1,3} \d{1,8} (?!\d) )+
    )
    """,
    re.VERBOSE,
)

# account, a/c, ac, acc, acct, acnt, accnt, khata, khaata, khate, खाता, खाते, अकाउंट, and ifsc.
# The short ones must stand alone. Otherwise "ac" would match inside "back".
ACCOUNT_WORD = re.compile(
    r"account|(?<![a-z])(?:a/c|ac|acc|acct|acnt|accnt)(?![a-z])|khaa?t[ae]|खात[ाे]|अकाउंट|ifsc",
    re.IGNORECASE,
)


def find_aadhaar(text):
    """Returns two lists of (start, end): numbers that pass the checksum, and mistyped ones."""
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

    # A number that shares digits with a real Aadhaar is not a mistyped one.
    used = {position for start, end in passing for position in range(start, end)}
    mistyped = [span for span in mistyped if used.isdisjoint(range(*span))]
    return passing, mistyped


def find_mobile(text):
    """Returns the (start, end) of everything that could be a mobile number."""
    spans = []
    for match in MOBILE.finditer(text):
        start, end = match.span(1)
        if not PNR_JUST_BEFORE.search(text[max(0, start - NEARBY) : start]):
            spans.append((start, end))
    return spans


def find_account(text):
    """Returns the (start, end) of every bank account number."""
    # In "SBIN0123456 8832 2238 6368" the digits of the IFSC would join the account.
    # So we first write "IFSCxxxxxxx" over each IFSC. The length stays the same, which
    # keeps all positions right, and the word IFSC still works as a clue.
    text = IFSC.sub(lambda match: "IFSC".ljust(len(match.group()), "x"), text)

    spans = []
    for match in ACCOUNT_DIGITS.finditer(text):
        start, end = match.span()
        digits = re.sub("[ -]", "", match.group())
        before = text[max(0, start - NEARBY) : start]
        after = text[end : end + NEARBY]
        has_clue = ACCOUNT_WORD.search(before) or ACCOUNT_WORD.search(after)
        if len(digits) >= 9 and has_clue:
            spans.append((start, end))
    return spans


def settle_overlaps(text, places):
    """Makes sure that no two matches share a character.

    Each place is (type, start, end). The longer match wins. In a tie, the one that
    comes first in the list wins.
    """
    owner = {}  # position in the text -> the winner it belongs to
    winners = []
    losers = []
    # sorted() keeps the order of places with the same length.
    for pii_type, start, end in sorted(places, key=lambda place: place[1] - place[2]):
        if any(position in owner for position in range(start, end)):
            losers.append((start, end))
            continue
        winner = {"type": pii_type, "start": start, "end": end}
        winners.append(winner)
        for position in range(start, end):
            owner[position] = winner

    # In "85000 98765 43210" both "85000 98765" and "98765 43210" look like a mobile
    # number. One wins, but the other may be the real one. So a loser's leftover digits
    # join the winner beside them, and nothing stays visible.
    for start, end in losers:
        winner = next(owner[position] for position in range(start, end) if position in owner)
        for position in range(start, end):
            if position in owner:
                winner = owner[position]
            elif text[position].isalnum():
                owner[position] = winner
                winner["start"] = min(winner["start"], position)
                winner["end"] = max(winner["end"], position + 1)
    return winners


def find_pii(text):
    """Returns every match in the order it appears in the text. Matches never overlap.

    Each match gives the type, the value, and where it is: text[start:end].
    This is the same form as the answer key in eval/, so the two can be compared.
    """
    passing, mistyped = find_aadhaar(text)

    # The order decides ties, so the types we are most sure of come first. An account
    # and a mistyped Aadhaar come last, because they rest only on a word close by.
    places = [("AADHAAR", *span) for span in passing]
    places += [("PAN", *match.span()) for match in PAN.finditer(text)]
    places += [("IFSC", *match.span()) for match in IFSC.finditer(text)]
    places += [("UPI", *match.span(1)) for match in UPI.finditer(text)]
    places += [("PHONE", *span) for span in find_mobile(text)]
    places += [("ACCOUNT", *span) for span in find_account(text)]
    places += [("AADHAAR", *span) for span in mistyped]

    matches = settle_overlaps(text, places)
    for match in matches:
        match["value"] = text[match["start"] : match["end"]]
    return sorted(matches, key=lambda match: match["start"])
