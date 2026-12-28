"""Finds Indian PII in a message and says exactly where it is.

PAN and IFSC have a shape that few other things share, so a pattern is enough.
Their patterns have two parts:

1. Joined: ABCPK1234F. Capitals or small letters, and other text may touch it,
   because people forget spaces ("panABCPK1234F hai").
2. Spaced: ABCPK 1234 F. Capitals only, and it must stand alone. Otherwise
   ordinary words would match, such as "total 5000 h" ("the total is 5000").
   In small letters, a PAN with gaps needs the word "pan" close by.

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

# The same shape with gaps, in capitals or small letters. It only counts with PAN_WORD
# close by.
PAN_WITH_GAPS = re.compile(
    r"(?<![A-Z0-9])[A-Z]{3}[ABCFGHJLPT][A-Z][ -]?\d{4}[ -]?[A-Z](?![A-Z0-9])", re.IGNORECASE
)
PAN_WORD = re.compile(r"(?<![a-z])pan(?![a-z])|पैन", re.IGNORECASE)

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

# 12 digits, with up to 3 spaces or dashes between them ("2345 - 6789 - 0124"), or one
# dot ("2345.6789.0124"). A dot and a space is usually the end of a sentence.
# No digit may touch either end, and no "+" may come first: +91 98765 43210 has
# 12 digits too, but it is a phone number.
# (?= ... ) looks ahead without moving on, so we also get numbers that overlap.
# We need them all: in "otp 4829 2345 6789 0124" the Aadhaar is not the first one.
TWELVE_DIGITS = re.compile(r"(?<![\d+])(?=(\d(?:(?:[ -]{0,3}|\.)\d){11})(?!\d))")

# An Aadhaar typed with one digit too few or too many. It only counts in one piece and
# with AADHAAR_WORD close by. An Aadhaar never starts with 0 or 1.
WRONG_LENGTH = re.compile(r"(?<![\d+])[2-9२-९]\d{10}(?:\d\d)?(?!\d)")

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
        ( [6-9६-९] (?: (?: [ -]{0,3} | \. ) \d ){9} )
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
# Then we accept one of three things:
# 1. A known handle, joined or with spaces: "kavita49 @ ybl". It may not be the start of
#    an email or web address, such as help@paytm.com.
# 2. The same with a space only before the @, if the name has letters and then a digit:
#    "kavita49 @ybl". Without a digit it could be a social media name: "follow @paytm".
# 3. Any other word of 3 or more letters, but only joined, and with no dot and letter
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
        |
        [A-Z][A-Z._-]*\d[\dA-Z._-]* [ ]{{1,3}}@ (?: {"|".join(KNOWN_HANDLES)} ) (?! [\dA-Z] )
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


# Numbers copied from a website or a contact list can hold characters that look like a
# space or a dash, or that can't be seen at all. We read them all as a plain " " or "-".
ODD_SPACES = [0xA0, *range(0x2000, 0x2010), *range(0x2028, 0x2030), *range(0x205F, 0x2070)]
ODD_SPACES += [0xAD, 0x3000, 0xFEFF]
ODD_DASHES = [*range(0x2010, 0x2016), 0x2212]
PLAIN = dict.fromkeys(ODD_SPACES, " ") | dict.fromkeys(ODD_DASHES, "-")


def plain(text):
    """Returns the text with plain spaces and dashes. Every position stays the same."""
    return text.translate(PLAIN)


def has_clue(word, text, start, end):
    """Says whether the word is close to text[start:end], before or after it."""
    before = text[max(0, start - NEARBY) : start]
    after = text[end : end + NEARBY]
    return bool(word.search(before) or word.search(after))


def find_pan(text):
    """Returns the (start, end) of every PAN."""
    spans = [match.span() for match in PAN.finditer(text)]
    for match in PAN_WITH_GAPS.finditer(text):
        if has_clue(PAN_WORD, text, *match.span()):
            spans.append(match.span())
    return spans


def find_aadhaar(text):
    """Returns two lists of (start, end): sure ones and unsure ones.

    There are two clues: the checksum, and the word "aadhaar" close by. Sure means both.
    Unsure means only one. The checksum alone can be luck: about 1 in 12 random 12-digit
    numbers passes.
    """
    sure = []
    only_checksum = []
    only_word = []
    for match in TWELVE_DIGITS.finditer(text):
        span = match.span(1)
        passes = is_valid_aadhaar(re.sub("[ .-]", "", match.group(1)))
        word_nearby = has_clue(AADHAAR_WORD, text, *span)
        if passes and word_nearby:
            sure.append(span)
        elif passes:
            only_checksum.append(span)
        # One wrong digit fails the checksum, but the other 11 still say a lot about
        # the person. So the word alone is enough too.
        elif word_nearby:
            only_word.append(span)
    for match in WRONG_LENGTH.finditer(text):
        if has_clue(AADHAAR_WORD, text, *match.span()):
            only_word.append(match.span())

    # In "aadhar otp 4829 2345 6789 0124", the wrong guess "4829 2345 6789" shares digits
    # with the real Aadhaar. So we drop guesses that overlap a number with the checksum.
    used = {position for span in sure + only_checksum for position in range(*span)}
    only_word = [span for span in only_word if used.isdisjoint(range(*span))]
    return sure, only_checksum + only_word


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
        if len(digits) >= 9 and has_clue(ACCOUNT_WORD, text, start, end):
            spans.append((start, end))
    return spans


def settle_overlaps(text, places):
    """Makes sure that no two matches share a character, and returns them in order.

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

    for winner in winners:
        winner["value"] = text[winner["start"] : winner["end"]]
    return sorted(winners, key=lambda winner: winner["start"])


def find_pii(text):
    """Returns every match in the order it appears in the text. Matches never overlap.

    Each match gives the type, the value, and where it is: text[start:end].
    This is the same form as the answer key in eval/, so the two can be compared.
    """
    original = text
    text = plain(text)
    sure_aadhaar, unsure_aadhaar = find_aadhaar(text)

    # The order decides ties, so the types we are most sure of come first. An unsure
    # Aadhaar comes after an account: "a/c" close by says more than a lucky checksum.
    places = [("AADHAAR", *span) for span in sure_aadhaar]
    places += [("PAN", *span) for span in find_pan(text)]
    places += [("IFSC", *match.span()) for match in IFSC.finditer(text)]
    places += [("UPI", *match.span(1)) for match in UPI.finditer(text)]
    places += [("PHONE", *span) for span in find_mobile(text)]
    places += [("ACCOUNT", *span) for span in find_account(text)]
    places += [("AADHAAR", *span) for span in unsure_aadhaar]

    # The values must come from the original text, so that restoring gives it back exactly.
    return settle_overlaps(original, places)
