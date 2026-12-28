# Phase 2: Detect and mask

**Goal:** find Aadhaar, PAN, phone, UPI ID, bank account and IFSC in a message, swap them for labels, and put them back in the reply.

**Status:** in progress. This page becomes a full guide when the phase ends.

- [x] 2.1 PAN and IFSC
- [x] 2.2 Aadhaar
- [x] 2.3 Phone
- [x] 2.4 UPI ID
- [x] 2.5 Bank account
- [ ] 2.6 Overlapping matches
- [ ] 2.7 Mask values with labels
- [ ] 2.8 Restore values in replies
- [ ] 2.9 Measure on the development messages and fix misses

## `shield/detectors.py` (2.1 to 2.5)

**What it does:** finds all six types of PII in a message and says exactly where they are. It doesn't mask them yet.

**Why we start with PAN and IFSC:** they mix letters and digits in a fixed order, so few other things look like them. Numbers such as Aadhaar are harder.

### The shapes

| Type | Shape | Example |
|---|---|---|
| PAN | 5 letters, 4 digits, 1 letter. The 4th letter is one of ten | `ABCPK1234F` |
| IFSC | 4 letters, a zero, 6 letters or digits | `SBIN0123456` |

The 4th letter of a PAN says who holds it, such as P for a person or C for a company.

### The PAN pattern

```python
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
```

| Piece | Meaning |
|---|---|
| `[A-Z]{3}` | Three letters |
| `[ABCFGHJLPT]` | One of these ten letters |
| `\d{4}` | Four digits. Hindi digits count too |
| `(?i: ... )` | Ignore capitals or small letters in here |
| <code>&#124;</code> | Or |
| `[ -]?` | A space, a dash, or nothing |
| `(?<![A-Za-z0-9])` | No letter or digit just before |
| `(?![A-Za-z0-9])` | No letter or digit just after |
| `re.VERBOSE` | Lets us spread the pattern over several lines |

The first part finds joined values such as `abcpk1234f`, even inside other text. The second part finds values with gaps such as `ABCPK 1234 F`. It is stricter, because "total 5000 h" has the same shape.

### The IFSC pattern

It works the same way, with one addition: `(?!\d)` means "no digit just after". Without it, `call09309129256` would match, although that is a phone number.

### Aadhaar: two ways to be sure

An order number can also have 12 digits, so the shape alone is not enough. A 12-digit number counts as an Aadhaar if either is true:

1. It passes the checksum from Phase 1.
2. The word "aadhaar" is within 50 characters. This catches typing mistakes: one wrong digit fails the checksum, but the other 11 digits still say a lot about the person.

### The Aadhaar patterns

```python
TWELVE_DIGITS = re.compile(r"(?<![\d+])(?=(\d(?:[ -]{0,3}\d){11})(?!\d))")
AADHAAR_WORD = re.compile(r"a+dh+a*r|आधार", re.IGNORECASE)
```

| Piece | Meaning |
|---|---|
| `(?<![\d+])` | No digit and no plus sign just before. `+91 98765 43210` has 12 digits too, but it is a phone number |
| `\d(?:[ -]{0,3}\d){11}` | One digit, then 11 more, with up to 3 spaces or dashes before each |
| `(?!\d)` | No digit just after |
| `(?= ... )` | Look ahead without moving on, so we also get numbers that overlap |
| `a+dh+a*r` | One or more `a`, then `d`, one or more `h`, any number of `a`, then `r`: aadhaar, adhar, adhr |

Why overlaps matter: in `otp 4829 2345 6789 0124`, the first 12 digits are `4829 2345 6789`. A normal search would take those, move past them, and never see the real Aadhaar.

### `find_aadhaar(text)`

```python
    for match in TWELVE_DIGITS.finditer(text):
        start, end = match.span(1)
        digits = re.sub("[ -]", "", match.group(1))
        if is_valid_aadhaar(digits):
            passing.append((start, end))
        elif AADHAAR_WORD.search(text[max(0, start - NEARBY) : end + NEARBY]):
            mistyped.append((start, end))
```

- `match.span(1)` gives the start and end of the number.
- `re.sub("[ -]", "", ...)` removes spaces and dashes, because the checksum needs digits only.
- `text[max(0, start - NEARBY) : end + NEARBY]` is the text around the number. `max(0, ...)` is there because a negative position would count from the end of the text.

```python
    return remove_overlaps(passing + mistyped)
```

`passing + mistyped` puts the sure ones first. Otherwise, in `aadhar otp 4829 2345 6789 0124`, the wrong guess `4829 2345 6789` would win and `0124` would stay in the message.

### `remove_overlaps(spans)`

```python
    kept = []
    used = set()
    for start, end in spans:
        if used.isdisjoint(range(start, end)):
            kept.append((start, end))
            used.update(range(start, end))
    return kept
```

- A span is a start and an end position.
- `used` remembers which positions are already taken.
- `isdisjoint` means "nothing in common", so a span that overlaps an earlier one is skipped.

It was part of `find_aadhaar` in 2.2. It became its own function in 2.3, because phone numbers need it too. It only compares matches of the same type; comparing different types is 2.6.

### The phone pattern

```python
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
```

| Piece | Meaning |
|---|---|
| `[9९][1१]` | 91, in English or Hindi digits |
| `(?: ... )?` | The prefix may be there or not |
| `[6-9६-९]` | The first digit is 6, 7, 8 or 9 |
| `(?: [ -]{0,3}\d ){9}` | Nine more digits, with up to 3 spaces or dashes before each |

The prefix is there for joined numbers such as `919876543210`. In `+91 98765 43210`, the search simply starts after the gap. The prefix is not part of the value (decision 22).

### `find_mobile(text)`

```python
    for match in MOBILE.finditer(text):
        start, end = match.span(1)
        if not PNR_JUST_BEFORE.search(text[max(0, start - NEARBY) : start]):
            spans.append((start, end))
    return remove_overlaps(spans)
```

A mobile number has no checksum, so every number with the right shape counts. The one exception is a train ticket number (PNR). `PNR_JUST_BEFORE` matches "pnr", "PNR no. " or "pnr number is " at the very end of the text before the number. So "pnr nahi mila, 9876543210 pe call karo" still finds the phone number.

### The UPI pattern

A UPI ID is a name, an @ and a handle, as in `rahul92@okaxis`. The handle names a bank or app. An email looks similar, but has a dot and more letters after the handle.

```python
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
```

| Piece | Meaning |
|---|---|
| `(?<![\dA-Z._-])` | Start only at the beginning of a word. This keeps the search fast |
| `[._-]*` | Skip dots and dashes before the name |
| `[\dA-Z] [\dA-Z._-]*` | The name: a letter or digit, then letters, digits, dots, dashes or underscores |
| `@[ ]{{0,3}}` | The @, and up to 3 spaces after it |
| `[ ]{{1,3}}@[ ]{{1,3}}` | The @ with spaces on both sides |
| <code>{"&#124;".join(KNOWN_HANDLES)}</code> | Any handle on our list: `abfspay` or `allbank` or `apl` and so on |
| <code>(?! ... \.(?:com&#124;co&#124;...)\b )</code> | Not followed by .com and similar, so `help@paytm.com` stays an email |
| `@[A-Z]{{3,}}` | Or any other word of 3 or more letters, joined to the @ |
| `(?! ... \.[A-Z] )` | Not followed by a dot and a letter, so `neha@example.com` stays an email |

The `f` in `rf"""` lets us put the list of handles into the pattern. In such text, a normal `{` must be written as `{{`.

**Why the speed matters:** without the first piece, the search starts again at every letter of a long word and reads to its end each time. Double the length means four times the work, so one long message could freeze the server.

### The account patterns

A bank account number has no checksum and no fixed length, so we need a clue close by.

```python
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

ACCOUNT_WORD = re.compile(
    r"account|(?<![a-z])(?:a/c|ac|acc|acct|acnt|accnt)(?![a-z])|khaa?t[ae]|खात[ाे]|अकाउंट|ifsc",
    re.IGNORECASE,
)
```

| Piece | Meaning |
|---|---|
| `\d{9,18} (?!\d)` | 9 to 18 digits in one piece |
| `\d{1,8} (?!\d) (?: [ -]{1,3} \d{1,8} (?!\d) )+` | A group of 1 to 8 digits, then one or more groups after spaces or dashes |
| `(?<![a-z])(?:a/c ... )(?![a-z])` | The short forms must stand alone, so "ac" doesn't match inside "back" |
| `khaa?t[ae]` | khata, khaata, khate or khaate |

Trying "one piece" first keeps neighbours out: in `a/c 12345678901 500 rs`, only the account is taken.

### `find_account(text)`

```python
    text = IFSC.sub(lambda match: "IFSC".ljust(len(match.group()), "x"), text)
```

In `SBIN0123456 1234 5678 9012 3456`, the digits at the end of the IFSC would join the account. So we first cover each IFSC with `IFSCxxxxxxx`.

- `sub` replaces every match. The `lambda` is a small function that makes the replacement.
- `ljust` adds `x` on the right until the length is the same as before. All positions stay right.
- The word `IFSC` stays in the text on purpose, because it is one of our clues.

```python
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
```

It looks for a clue in the 50 characters before the number and the 50 after it. The length is checked here, because the pattern can't add up the digits of several groups.

### `find_pii(text)`

```python
    places = [("AADHAAR", start, end) for start, end in find_aadhaar(text)]
    places += [("PHONE", start, end) for start, end in find_mobile(text)]
    places += [("ACCOUNT", start, end) for start, end in find_account(text)]
    places += [("UPI", *match.span(1)) for match in UPI.finditer(text)]
    for pii_type, pattern in PATTERNS.items():
        for match in pattern.finditer(text):
            places.append((pii_type, match.start(), match.end()))

    places.sort(key=lambda place: place[1])
    return [
        {"type": pii_type, "value": text[start:end], "start": start, "end": end}
        for pii_type, start, end in places
    ]
```

- It collects the places from every detector. `PATTERNS` holds the types that need only a pattern.
- `finditer` goes through the text and gives every match.
- `sort` puts them in reading order. `key=lambda place: place[1]` means "sort by the start position".
- Masking in 2.7 needs the positions to cut out the right letters.

The result has the same form as the answer key from Phase 1, so a test can compare them directly.

## `tests/test_detectors.py` (2.1 to 2.5)

**What it does:** checks what the detector finds, what it leaves alone, and that positions are exact.

- The "leaves alone" list matters as much as the "finds" list. It holds near misses such as `ABCPK123F`, and ordinary text such as "march 2026 k baad".
- One test runs all 75 practice messages and compares the matches with the answer key. It never uses the exam.
- That test skips a match that is only part of a correct answer, such as a phone number inside a UPI ID. Subtask 2.6 should remove the need for this.
- One test times long, awkward messages, so a slow pattern can't slip in.

## New terms

- **Detector:** code that finds PII in text.
- **Regex** (regular expression): a small language for describing the shape of text to search for.
- **False match:** something the detector finds that is not PII.
- **GSTIN:** the tax number of a business in India. Characters 3 to 12 are the owner's PAN.
- **Context:** the words around a value, used as a clue to what it is.
- **PNR:** the 10-digit number of an Indian train ticket.
- **Prefix:** something added to the front, such as +91.
- **Handle:** the part of a UPI ID after the @, such as `okaxis`.
