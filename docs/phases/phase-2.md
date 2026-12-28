# Phase 2: Detect and mask

Finished on 2026-12-28. The code below is shown as it was at the end of this phase, with its comments left out. Later phases may change it.

## What we achieved

**Goal:** find Aadhaar, PAN, phone, UPI ID, bank account and IFSC in a message, swap them for labels, and put them back in the reply.

- A detector for all six types, in Hinglish, Hindi and English.
- Masking: `aadhar 2345 6789 0124` becomes `aadhar [AADHAAR_1]`.
- Restoring: labels in the LLM's reply become the real values again.
- A scoring script. On the 75 practice messages it shows 100% recall and precision. **This is not our final score:** we built the detector while looking at these messages. The exam decides, in Phase 6.
- 344 automated tests, all passing.

**Not built yet:** the server doesn't use any of this. No LLM is called, and consent, logging and erasure don't exist. Some PII still slips through: `docs/TESTING.md` lists the known limits under 2.9.

| Subtask | Result |
|---|---|
| 2.1 | PAN and IFSC |
| 2.2 | Aadhaar |
| 2.3 | Phone |
| 2.4 | UPI ID |
| 2.5 | Bank account |
| 2.6 | Overlapping matches settled |
| 2.7 | Values swapped for labels |
| 2.8 | Values restored in replies |
| 2.9 | Scoring script, and four known leaks fixed |

## How the files work together

```
message  -->  masking.py: mask()  -->  masked message  -->  LLM (Phase 3)
                   |        \                                   |
             detectors.py    label -> real value                |
                   |         (in memory only)                   v
             checksum.py             \-----------------> masking.py: restore()  -->  reply
```

1. `mask()` asks `find_pii()` in `detectors.py` where the PII is.
2. For Aadhaar, `detectors.py` asks `checksum.py` whether the last digit fits.
3. `mask()` swaps each value for a label, and remembers which label stands for what.
4. When the reply comes, `restore()` swaps the labels back.

Separately, `eval/score.py` runs `find_pii()` on the practice messages and compares the result with the answer key.

---

## `shield/detectors.py` (2.1 to 2.6, and 2.9)

> Subtask 3.4 changed this file a little. The code below is from the end of Phase 2. See [Phase 3](phase-3.md).

**What it does:** finds PII in a message and says exactly where it is.

**The main idea:** the less a value proves about itself, the more help we need from the words around it.

| Type | What the value itself tells us | Extra help we need |
|---|---|---|
| PAN, IFSC | Letters and digits in a fixed order | Only for a PAN in small letters with gaps |
| UPI ID | An @ and a handle | None |
| Aadhaar | 12 digits with a checksum | The word "aadhaar", if the checksum fails |
| Phone | 10 digits starting with 6 to 9 | The word "pnr" just before it means it is not a phone number |
| Bank account | Only that it has 9 to 18 digits | Always an account word or an IFSC |

### Reading a pattern

A regex describes the shape of the text we search for. These pieces appear again and again:

| Piece | Meaning |
|---|---|
| `[A-Z]{3}` | Three letters |
| `\d{4}` | Four digits. Hindi digits count too |
| `[ -]?` | A space, a dash, or nothing |
| `[ -]{0,3}` | Up to 3 spaces or dashes |
| <code>a&#124;b</code> | a or b |
| `(?: ... )` | A group |
| `(?<!\d)` | No digit just before |
| `(?!\d)` | No digit just after |
| `(?i: ... )` or `re.IGNORECASE` | Ignore capitals or small letters |
| `re.VERBOSE` | Lets us spread a pattern over several lines |

### PAN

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

PAN_WITH_GAPS = re.compile(
    r"(?<![A-Z0-9])[A-Z]{3}[ABCFGHJLPT][A-Z][ -]?\d{4}[ -]?[A-Z](?![A-Z0-9])", re.IGNORECASE
)

PAN_WORD = re.compile(r"(?<![a-z])pan(?![a-z])|पैन", re.IGNORECASE)


def find_pan(text):
    spans = [match.span() for match in PAN.finditer(text)]
    for match in PAN_WITH_GAPS.finditer(text):
        if has_clue(PAN_WORD, text, *match.span()):
            spans.append(match.span())
    return spans
```

A PAN is 5 letters, 4 digits and 1 letter. The 4th letter says who holds it, such as P for a person, and only ten letters are used.

- **`PAN`, first part:** joined values such as `abcpk1234f`, even when other text touches them. A GSTIN, the tax number of a business, contains the owner's PAN, and this finds it.
- **`PAN`, second part:** values with gaps such as `ABCPK 1234 F`, but only in capitals.
- **`PAN_WITH_GAPS`:** the same in small letters. "total 5000 h" ("the total is 5000") has this shape too, so it only counts near the word "pan".

### IFSC

```python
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
```

An IFSC is 4 letters for the bank, a zero, and 6 letters or digits for the branch. Without `(?!\d)`, `call09309129256` would match, although that is a phone number.

### Looking for clues

```python
NEARBY = 50


def has_clue(word, text, start, end):
    before = text[max(0, start - NEARBY) : start]
    after = text[end : end + NEARBY]
    return bool(word.search(before) or word.search(after))
```

- `text[a:b]` cuts out the text from position a up to b.
- `max(0, ...)` is there because a negative position would count from the end of the text.
- 50 characters is a judgment, not a measured best value.

### Aadhaar

```python
TWELVE_DIGITS = re.compile(r"(?<![\d+])(?=(\d(?:(?:[ -]{0,3}|\.)\d){11})(?!\d))")
WRONG_LENGTH = re.compile(r"(?<![\d+])[2-9२-९]\d{10}(?:\d\d)?(?!\d)")
AADHAAR_WORD = re.compile(r"a+dh+a*r|आधार", re.IGNORECASE)


def find_aadhaar(text):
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
        elif word_nearby:
            only_word.append(span)
    for match in WRONG_LENGTH.finditer(text):
        if has_clue(AADHAAR_WORD, text, *match.span()):
            only_word.append(match.span())

    used = {position for span in sure + only_checksum for position in range(*span)}
    only_word = [span for span in only_word if used.isdisjoint(range(*span))]
    return sure, only_checksum + only_word
```

- `(?= ... )` in `TWELVE_DIGITS` looks ahead without moving on. In `otp 4829 2345 6789 0124`, a normal search would take `4829 2345 6789`, move past it, and never see the real Aadhaar.
- `[\d+]` before the number also refuses a plus sign, because `+91 98765 43210` has 12 digits too.
- `a+dh+a*r` means one or more `a`, then `d`, one or more `h`, any number of `a`, then `r`. It covers aadhaar, aadhar, adhar and adhr.
- `WRONG_LENGTH` finds 11 or 13 digits: a digit was left out or added.

There are two clues: the checksum and the word. With both we are **sure**. With one we are **unsure**, but we still hide the number, because 11 correct digits out of 12 say a lot about a person.

`used` holds the positions of all numbers that pass the checksum. A set with `isdisjoint` ("nothing in common") is a quick way to ask whether two numbers share digits.

### Phone

```python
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

PNR_JUST_BEFORE = re.compile(r"(?:pnr|पीएनआर)(?:[ .:#-]|number|no|is|नंबर)*\Z", re.IGNORECASE)


def find_mobile(text):
    spans = []
    for match in MOBILE.finditer(text):
        start, end = match.span(1)
        if not PNR_JUST_BEFORE.search(text[max(0, start - NEARBY) : start]):
            spans.append((start, end))
    return spans
```

- `[6-9६-९]` is the first digit, in English or Hindi.
- The second line allows a prefix stuck to the number, as in `919876543210`. The prefix is not part of the value.
- `\Z` means the very end. So `PNR_JUST_BEFORE` matches only when "pnr" comes directly before the number. "pnr nahi mila, 9876543210 pe call karo" still finds the phone number.

### UPI ID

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
        |
        [A-Z][A-Z._-]*\d[\dA-Z._-]* [ ]{{1,3}}@ (?: {"|".join(KNOWN_HANDLES)} ) (?! [\dA-Z] )
    )
    """,
    re.VERBOSE | re.IGNORECASE,
)
```

`KNOWN_HANDLES` is a list of 53 handles, such as `okaxis` and `ybl`. The pattern accepts three forms:

1. A known handle, joined or with spaces: `rahul92@okaxis`, `kavita49 @ ybl`.
2. Any other word of 3 or more letters, only joined: `rahul92@newbank`. If a dot and a letter follow, it is an email.
3. A space only before the @, if the name has letters and then a digit: `kavita49 @ybl`. "follow @paytm" has no digit, so it is left alone.

The `f` in `rf"""` lets us put the list into the pattern. In such text, a normal `{` is written as `{{`.

**Speed:** `(?<![\dA-Z._-])` makes the search start only at the beginning of a word. Without it, one message of 100,000 letters was still not finished after about 4 minutes.

### Bank account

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


def find_account(text):
    text = IFSC.sub(lambda match: "IFSC".ljust(len(match.group()), "x"), text)

    spans = []
    for match in ACCOUNT_DIGITS.finditer(text):
        start, end = match.span()
        digits = re.sub("[ -]", "", match.group())
        if len(digits) >= 9 and has_clue(ACCOUNT_WORD, text, start, end):
            spans.append((start, end))
    return spans
```

- `ACCOUNT_DIGITS` finds 9 to 18 digits in one piece, or several smaller groups.
- The first line covers each IFSC with `IFSCxxxxxxx`. Otherwise, in `SBIN0123456 1234 5678 9012`, the digits of the IFSC would join the account. `ljust` adds `x` until the length is the same as before, so all positions stay right.
- `lambda` is a small function without a name.

### Overlapping matches

```python
def settle_overlaps(text, places):
    owner = {}
    winners = []
    losers = []
    for pii_type, start, end in sorted(places, key=lambda place: place[1] - place[2]):
        if any(position in owner for position in range(start, end)):
            losers.append((start, end))
            continue
        winner = {"type": pii_type, "start": start, "end": end}
        winners.append(winner)
        for position in range(start, end):
            owner[position] = winner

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
```

Two matches can share the same digits, but one digit can't get two labels.

1. **The longer match wins.** `place[1] - place[2]` is start minus end, so longer places give smaller numbers and are sorted first. In `9876543210@ybl`, the UPI ID beats the phone number inside it.
2. **In a tie, the first in the list wins.** `sorted` keeps the order of equal items.
3. **Leftovers are hidden too.** In `85000 98765 43210`, both `85000 98765` and `98765 43210` look like a phone number. We can't know which is right, so the whole stretch is hidden.

`owner` remembers which winner each position belongs to. Looking up a position in a dictionary is quick, even in a long message.

### `find_pii(text)`

```python
def find_pii(text):
    sure_aadhaar, unsure_aadhaar = find_aadhaar(text)

    places = [("AADHAAR", *span) for span in sure_aadhaar]
    places += [("PAN", *span) for span in find_pan(text)]
    places += [("IFSC", *match.span()) for match in IFSC.finditer(text)]
    places += [("UPI", *match.span(1)) for match in UPI.finditer(text)]
    places += [("PHONE", *span) for span in find_mobile(text)]
    places += [("ACCOUNT", *span) for span in find_account(text)]
    places += [("AADHAAR", *span) for span in unsure_aadhaar]

    matches = settle_overlaps(text, places)
    for match in matches:
        match["value"] = text[match["start"] : match["end"]]
    return sorted(matches, key=lambda match: match["start"])
```

This is the only function that other files use. The order of the list decides ties, from sure to unsure. An unsure Aadhaar comes after an account, because "a/c" close by says more than a checksum that may have passed by luck.

`*span` unpacks a pair: `("PAN", *(5, 15))` becomes `("PAN", 5, 15)`.

The result has the same form as the answer key from Phase 1, so the two can be compared directly.

---

## `shield/masking.py` (2.7 and 2.8)

> Subtask 3.4 changed this file a little. The code below is from the end of Phase 2. See [Phase 3](phase-3.md).

**What it does:** swaps PII for labels, and back again.

**Why labels, not stars:** with `[PAN_1]` and `[PAN_2]`, the LLM still knows what kind of value it is, and that there are two different ones. And we can put the real values back.

### Labels

```python
TYPES = "AADHAAR|PAN|IFSC|PHONE|UPI|ACCOUNT"

LABEL = re.compile(
    rf"\[({TYPES})[ _-](\d{{1,6}})\] | (?<![A-Z\d_])({TYPES})_(\d{{1,6}})(?!\d)",
    re.VERBOSE | re.IGNORECASE,
)


def correct_form(match):
    pii_type = match.group(1) or match.group(3)
    number = match.group(2) or match.group(4)
    return f"[{pii_type.upper()}_{int(number)}]"
```

An LLM may copy a label slightly wrong, so `[pan_1]`, `[PAN 1]` and `PAN_1` all count. `correct_form` turns each of them into `[PAN_1]`. "PAN 1" without brackets doesn't count, because it could be ordinary text.

### `mask(texts)`

```python
def mask(texts):
    already_typed = {correct_form(match) for text in texts for match in LABEL.finditer(text)}

    values = {}
    labels = {}
    counts = Counter()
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
    while True:
        counts[pii_type] += 1
        label = f"[{pii_type}_{counts[pii_type]}]"
        if label not in already_typed:
            return label
```

- It takes all the messages of a request together, so the same value gets the same label everywhere.
- `labels` answers "does this value already have a label?". `values` answers "what does this label stand for?".
- `Counter` is a dictionary that starts every count at 0.
- `copied_up_to` marks how far we have copied. For each match we add the text before it, then the label.
- `already_typed` holds labels that a user typed themselves. We never give those out, or the reply could put a real PAN where someone only wrote `[PAN_1]`.

`values` holds real PII. It must stay in memory, and never be logged or saved (decision 5).

### `restore(text, values)`

```python
def restore(text, values):
    def real_value(match):
        return values.get(correct_form(match), match.group())

    return LABEL.sub(real_value, text)
```

- `LABEL.sub` calls `real_value` for every label it finds, and puts the answer in its place.
- `values.get(a, b)` returns the value for `a`, or `b` if there is none. So a label we never gave out stays as it is.

---

## `eval/score.py` (2.9)

**What it does:** compares the detector with the answer key, and prints a table.

```bash
uv run python -m eval.score eval/messages_dev.jsonl
```

```python
def is_hidden(answer, matches):
    covered = set()
    for match in matches:
        covered.update(range(match["start"], match["end"]))
    return all(
        answer["start"] + i in covered
        for i, character in enumerate(answer["value"])
        if character.isalnum()
    )


def score(messages):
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
```

| Column | Question it answers |
|---|---|
| values | How many are in the answer key? |
| hidden | For how many is no letter or digit left visible? |
| recall | How many did we find with the right type, in exactly the right place? |
| precision | Of everything we reported, how much was right? |

"Hidden" is about leaks, and recall is also about the right label. An account labelled as a phone number lowers recall, but nothing leaks.

```python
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
```

- `percent` shows `-` instead of dividing by zero.
- In `{pii_type:<9}`, `<9` means "fill up to 9 characters, text on the left". `>7` puts it on the right. That makes straight columns.

---

## The tests

### `tests/test_detectors.py`

- For every type there is a list of texts it must find, and a list it must leave alone. The second list matters as much: a detector that hides everything would pass the first.
- `test_settles_overlapping_matches` has an example for each overlap rule.
- `test_long_awkward_messages_are_quick` fails if a pattern becomes very slow.
- `test_practice_messages_match_the_answer_key` demands exactly the answer key for all 75 messages: every value, the right place, and nothing else.

### `tests/test_masking.py`

- Labels are right, repeated values share a label, and two requests share nothing.
- Labels that an LLM copied slightly wrong are restored, and unknown ones stay.
- All practice messages, masked and then restored, come back exactly as they were.

### `tests/test_score.py`

It scores a pretend detector whose mistakes we know in advance, so we can check that the score is right. `monkeypatch` swaps the real detector for the pretend one during one test only.

### Testing the tests

A passing test proves little if it can't fail. So we broke the code on purpose in a temporary copy, one small change at a time, and checked that some test fails. This is called **mutation testing**. It showed us several weak tests, which we improved.

---

## Check yourself

Try answering these without looking. An interviewer might ask something similar.

1. Why does an account number need a clue close by, but a PAN doesn't?
2. A number passes the Aadhaar checksum and stands next to "a/c". Which label does it get, and why?
3. What is the difference between "hidden" and recall?
4. Why does `mask()` take all messages at once?
5. We score 100% on the practice messages. Why don't we put that number in the README as our result?
6. What could happen to the server if a pattern is badly written?

## New terms

- **Detector:** code that finds PII in text.
- **Masking:** swapping a real value for a label.
- **Regex** (regular expression): a small language for describing the shape of text to search for.
- **Context:** the words around a value, used as a clue to what it is.
- **Recall:** of all the real PII, how much did we find?
- **Precision:** of everything we reported, how much was really PII?
- **False match (false positive):** something the detector reports that is not PII.
- **Span:** a start and an end position in a text.
- **Overfitting:** doing well on examples you have seen, but worse on new ones. This is why we keep an exam.
- **Mutation testing:** breaking code on purpose to check that the tests notice.
- **Handle:** the part of a UPI ID after the @, such as `okaxis`.
- **GSTIN:** the tax number of a business in India. Characters 3 to 12 are the owner's PAN.
- **PNR:** the 10-digit number of an Indian train ticket.
