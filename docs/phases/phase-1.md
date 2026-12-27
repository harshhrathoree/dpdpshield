# Phase 1: Test messages, before any detector

**Goal:** 60 practice messages and 300 exam messages with known answers, so we can measure honestly how much PII we catch.

**Status:** in progress. This page becomes a full guide when the phase ends.

- [x] 1.1 Aadhaar checksum (Verhoeff)
- [ ] 1.2 Fill message templates with fake values
- [ ] 1.3 60 development messages, used for tuning
- [ ] 1.4 300 test messages, then frozen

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

## New terms

- **Checksum:** an extra digit worked out from the others, used to spot typing mistakes.
- **Verhoeff:** the checksum formula used by Aadhaar, named after Jacobus Verhoeff.
