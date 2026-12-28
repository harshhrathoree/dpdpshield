# Phase 2: Detect and mask

**Goal:** find Aadhaar, PAN, phone, UPI ID, bank account and IFSC in a message, swap them for labels, and put them back in the reply.

**Status:** in progress. This page becomes a full guide when the phase ends.

- [x] 2.1 PAN and IFSC
- [ ] 2.2 Aadhaar
- [ ] 2.3 Phone
- [ ] 2.4 UPI ID
- [ ] 2.5 Bank account
- [ ] 2.6 Overlapping matches
- [ ] 2.7 Mask values with labels
- [ ] 2.8 Restore values in replies
- [ ] 2.9 Measure on the development messages and fix misses

## `shield/detectors.py` (2.1)

**What it does:** finds PAN and IFSC codes in a message and says exactly where they are. It doesn't mask them yet.

**Why we start with these two:** they mix letters and digits in a fixed order, so few other things look like them. Numbers such as Aadhaar are harder.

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

### `find_pii(text)`

```python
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
```

- `PATTERNS` holds one pattern per type, so adding a simple type later takes one line.
- `finditer` goes through the text and gives every match.
- `match.start()` and `match.end()` give the position. Masking in 2.7 needs it to cut out the right letters.
- `sorted` puts the matches in reading order. `key=lambda match: match["start"]` means "sort by the start position".

The result has the same form as the answer key from Phase 1, so a test can compare them directly.

## `tests/test_detectors.py` (2.1)

**What it does:** checks what the detector finds, what it leaves alone, and that positions are exact.

- The "leaves alone" list matters as much as the "finds" list. It holds near misses such as `ABCPK123F`, and ordinary text such as "march 2026 k baad".
- One test runs all 75 practice messages and compares the PANs and IFSCs with the answer key. It never uses the exam.

## New terms

- **Detector:** code that finds PII in text.
- **Regex** (regular expression): a small language for describing the shape of text to search for.
- **False match:** something the detector finds that is not PII.
- **GSTIN:** the tax number of a business in India. Characters 3 to 12 are the owner's PAN.
