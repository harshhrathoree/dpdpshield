# Phase 1: Test messages, before any detector

Finished on 2026-12-28. The code below is shown as it was at the end of this phase, with most comments left out. Later phases may change it.

## What we achieved

**Goal:** messages with known answers, so we can measure honestly how much PII we catch.

- A working Aadhaar checksum, compared with another library on 100,000 random numbers with 0 differences.
- A tool that fills templates with fake values and writes the answer key.
- 75 practice messages for tuning the detector.
- 360 exam messages, frozen: 300 in Hinglish and Hindi, 60 in English. The project owner wrote 70 of them.

**Not built yet:** the detector. Nothing is masked so far. We made the exam first so that it couldn't be shaped by what the detector finds easy.

| Subtask | Result |
|---|---|
| 1.1 | Aadhaar checksum (Verhoeff) |
| 1.2 | Templates filled with fake values, plus an answer key |
| 1.3 | Practice messages |
| 1.4 | Exam messages, frozen |

## How the files work together

```
messages_dev.jsonl  (practice) --\
                                  >--  fill_values.py  -->  messages + answer key
messages_test.jsonl (exam) ------/          |
                                      checksum.py
                              (gives fake Aadhaars a correct last digit)
```

In Phase 2, the detector will read the messages, and a scoring script will compare its findings with the answer key.

---

## `shield/checksum.py` (1.1)

**What it does:** checks whether a 12-digit number could be a real Aadhaar.

**Why we need it:** an order number can also have 12 digits. The checksum rules out about 9 in 10 random ones. We also use it in 1.2 to make fake numbers that look real.

### The two tables

`COMBINE` and `SHUFFLE` are fixed tables from the Verhoeff formula. We copy them and don't change them.

- `SHUFFLE` swaps a digit for another one, depending on its position.
- `COMBINE` merges two digits into one. It works like adding, except that order matters: `COMBINE[1][5]` is 6 but `COMBINE[5][1]` is 9. That is how it notices swapped digits.

### `checksum(digits)`

```python
    result = 0
    for position, digit in enumerate(reversed(digits)):
        shuffled = SHUFFLE[position % 8][int(digit)]
        result = COMBINE[result][shuffled]
    return result
```

- `reversed(digits)` goes from the last digit to the first, as the formula requires.
- `enumerate` counts along: position 0, 1, 2 and so on.
- `position % 8` is the remainder after dividing by 8, so after row 7 we start again at row 0.
- An answer of 0 means the last digit fits.

Small example with `2363`, reading from the right:

| Position | Digit | After SHUFFLE | COMBINE with the result so far | New result |
|---|---|---|---|---|
| 0 | 3 | 3 | `COMBINE[0][3]` | 3 |
| 1 | 6 | 3 | `COMBINE[3][3]` | 1 |
| 2 | 3 | 3 | `COMBINE[1][3]` | 4 |
| 3 | 2 | 1 | `COMBINE[4][1]` | 0 |

The final result is 0, so `2363` passes.

### `find_last_digit(digits)`

```python
    for last_digit in "0123456789":
        if checksum(digits + last_digit) == 0:
            return last_digit
```

It tries each digit until one fits. There is a faster way that needs a third table, but trying 10 digits is quick and easier to read.

### `is_valid_aadhaar(number)`

```python
    if len(number) != 12 or not number.isdecimal():
        return False
    if int(number[0]) < 2:
        return False
    return checksum(number) == 0
```

Three rules: exactly 12 digits, doesn't start with 0 or 1, and the last digit fits. It can't tell whether the number was really given to a person.

## `tests/test_checksum.py` (1.1)

**What it does:** proves the formula is right and stays right.

- It catches every single wrong digit and every swap of neighbours in our example number.
- `CHECKED_ELSEWHERE` holds 13 numbers whose last digits come from a separate library. Together they use every entry in both tables, so any mistyped entry makes a test fail.
- `@pytest.mark.parametrize` runs the same test once for each value in a list.

## `eval/fill_values.py` (1.2)

**What it does:** turns a template into a message with fake PII, and records exactly where each value is.

**Why we need it:** to score a detector we need the right answers. Marking them by hand in 300 messages would be slow and full of mistakes.

```
template:  mera adhar {AADHAAR:spaced} hai
message:   mera adhar 6939 3603 9587 hai
answer:    AADHAAR, text[11:25]
```

### Lists at the top

| Name | Meaning |
|---|---|
| `STYLES` | Which typing styles each type allows |
| `GROUPS` | Where to cut a value when it is spaced or dashed |
| `NAMES`, `UPI_HANDLES`, `BANK_CODES` | Parts used to build UPI IDs and IFSC codes |
| `HINDI_DIGITS` | Turns 0-9 into ०-९ |
| `PLACEHOLDER` | The pattern that finds `{TYPE}` or `{TYPE:style}` |

`PLACEHOLDER` is a **regular expression** (regex), a small language for describing text patterns. In `\{([A-Z]+)(?::([a-z]+))?\}`:
- `\{` and `\}` are the curly brackets.
- `([A-Z]+)` is one or more capital letters: the type.
- `(?::([a-z]+))?` is a colon and small letters: the style. The last `?` makes it optional.

### Styles

| Style | Example | Copies |
|---|---|---|
| `plain` | `968766329531` | Normal typing |
| `spaced` | `9687 6632 9531` | The way it is printed on a card |
| `dashed` | `9687-6632-9531` | Dashes instead of spaces |
| `messy` | `69393 60 39 587` | Uneven groups |
| `lower` | `qxuhp6329n` | No capital letters |
| `hindi` | `९६८७६६३२९५` | Hindi digits |
| `typo` | `968766329533` | An Aadhaar with a wrong last digit |
| `phone` | `8410291704@ybl` | A UPI ID made from a phone number |

A prefix such as `+91` goes in the template, not in the value: `+91 {PHONE}`. Leaving `+91` unmasked doesn't reveal anyone's number.

### Functions

| Function | Job |
|---|---|
| `random_digits`, `random_letters` | Small helpers |
| `make_plain_value` | Makes one fake value, written the official way |
| `split_into_groups` | Cuts a value into pieces |
| `make_value` | Makes a value, then applies the style |
| `fill` | Builds the whole message and its answer key |
| `load_messages` | Reads a file of templates and fills each one |

#### `make_plain_value`

One `if` for each type. For example:

```python
    if pii_type == "AADHAAR":
        first_11 = rng.choice("23456789") + random_digits(rng, 10)
        return first_11 + find_last_digit(first_11)
```

It picks a first digit from 2 to 9, adds 10 random digits, then uses our checksum to work out the last one.

```python
        holder = rng.choice("PPPPPPCHFT")
```

The 4th letter of a PAN says who holds it. `P` (a person) appears six times in the list, so it is picked most often.

#### `split_into_groups`

```python
    groups = []
    for size in sizes:
        if value:
            groups.append(value[:size])
            value = value[size:]
    return groups
```

It takes the first few characters as a group, keeps the rest, and repeats until nothing is left. `value[:size]` means "the first `size` characters", and `value[size:]` means "everything after them".

#### `make_value`

```python
    if style not in STYLES.get(pii_type, set()):
        raise ValueError(f"Unknown placeholder: {pii_type}:{style}")
```

First it checks that the type and style exist. `raise` stops the program with an error. Then it applies the style, for example:

```python
    if style == "messy":  # uneven groups, such as 98 765 4321 0
        sizes = [rng.randint(2, 5) for _ in value]
        return " ".join(split_into_groups(value, sizes))
```

It picks random group sizes from 2 to 5, cuts the value, and joins the pieces with spaces.

```python
    if style == "typo":  # a wrong last digit, so the checksum fails
        wrong_digits = string.digits.replace(value[-1], "")
        return value[:-1] + rng.choice(wrong_digits)
```

It takes the ten digits, removes the correct one, and picks from the other nine. `value[-1]` is the last character.

#### `fill`


```python
    rng = random.Random(f"dpdp-shield {message_id}")
```

`rng` is a random number generator. Starting it from the message ID (a **seed**) means the same ID always gives the same values. Everyone gets the same exam, and editing one message never changes another.

```python
        answers.append(
            {"type": pii_type, "value": value, "start": len(text), "end": len(text) + len(value)}
        )
        text += value
```

`text` is the message built so far, so its length is exactly where the next value starts. We note the answer first, then add the value.

```python
    if "{" in text or "}" in text:
        raise ValueError(f"Mistyped placeholder in message {message_id}")
```

A leftover bracket means a spelling mistake such as `{pan}`. We stop, so a broken message can't end up in the exam.

#### `load_messages`

```python
    with open(path, encoding="utf-8") as file:
        for line in file:
            row = json.loads(line)
            if row["id"] in seen_ids:
                raise ValueError(f"Repeated message ID: {row['id']}")
```

- `with open(...)` opens the file and closes it afterwards, even if something goes wrong.
- `encoding="utf-8"` is needed to read Hindi letters correctly.
- `json.loads` turns one line of text into a dictionary.
- Two messages with the same ID would get the same fake values, so a repeat is refused.

Each finished message keeps its language in `lang`, so we can score languages separately.

#### Running the file directly

```bash
uv run python -m eval.fill_values eval/messages_dev.jsonl
```

```python
if __name__ == "__main__":
```

This line means "only when the file is run directly". When a test imports the file, the code below it doesn't run.

## `tests/test_fill_values.py` (1.2)

**What it does:** checks that every type and style looks right, that answers point to the exact place, and that mistakes in templates are refused.

**Why we need it:** if the answer key were wrong, every score would be wrong too. This is the key check:

```python
    for answer in answers:
        assert text[answer["start"] : answer["end"]] == answer["value"]
```

It cuts the message at the noted positions and makes sure the piece is exactly the fake value.

## `eval/messages_dev.jsonl` (1.3)

**What it is:** 75 practice messages. JSONL means one JSON object per line.

**Why we need it:** we look at what the detector misses here and improve it. The exam messages stay separate, because tuning on the exam would make the score meaningless.

| Group | Messages |
|---|---|
| Hinglish | 53 |
| Hindi script | 7 |
| English | 15 |

15 of the 75 contain nothing to mask. Several are **look-alikes**, such as a 12-digit tracking number, or "paneer" and "panvel", which contain "pan".

One is unfair on purpose: `pnr 8524163097` looks exactly like a phone number. Only the word "pnr" gives it away.

## `eval/messages_test.jsonl` (1.4)

**What it is:** the exam, 360 messages. We don't tune the detector on it.

| Group | Messages | Nothing to mask |
|---|---|---|
| Hinglish and Hindi | 300 | 56 |
| English | 60 | 10 |

Each line looks like this:

```json
{"id": "test-001", "lang": "hinglish", "author": "owner", "template": "bhaiya mera {UPI} pe refund kyu nhi aaya abhi tak"}
```

`author` is `owner` for the 70 messages written by the project owner and `ai` for the 290 written by an AI assistant. The same assistant writes the detector, so its messages may be easier for that detector. Scoring the two groups separately will show whether that is true.

**A hard part we expect:** some messages give a bank account number without the word "account", such as `refund dusre {ACCOUNT} me aa sakta hai kya`.

## `tests/test_messages.py` (1.3 and 1.4)

**What it does:** checks both sets for size, balance, repeats, messages shared between them, and email addresses. It also freezes the exam.

```python
def fingerprint(messages):
    return hashlib.sha256(json.dumps(messages, sort_keys=True).encode()).hexdigest()
```

- `json.dumps` turns all the messages and answers into one long text.
- `sha256` turns that text into a short code, a **hash**. Changing one letter gives a completely different code.

```python
def test_exam_is_frozen():
    assert fingerprint(TEST) == EXAM_FINGERPRINT
```

`EXAM_FINGERPRINT` is the code we saved when we froze the exam. If they differ, the exam has changed and the test fails.

---

## Check yourself

Try answering these without looking. An interviewer might ask something similar.

1. Why did we write the exam before the detector?
2. What is the difference between the practice set and the exam?
3. Why does the exam include messages with nothing to mask?
4. A 12-digit number passes the Aadhaar checksum. Does that prove it is an Aadhaar?
5. Why do we use the message ID as the seed?

## New terms

- **Checksum:** an extra digit worked out from the others, used to spot typing mistakes.
- **Verhoeff:** the checksum formula used by Aadhaar, named after Jacobus Verhoeff.
- **Template:** a message with gaps to fill in.
- **Answer key (labels):** the correct answers we compare a detector with.
- **Seed:** the starting point of a random generator. The same seed gives the same "random" values.
- **Regular expression (regex):** a small language for describing text patterns.
- **Development set (dev set):** practice examples we may look at and tune on.
- **Test set:** exam examples we don't tune on, so the score is honest.
- **Look-alike:** something that resembles PII but isn't.
- **Hash (fingerprint):** a short code worked out from a file or text. Any change gives a different code.
