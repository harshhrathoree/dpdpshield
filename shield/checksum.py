"""Checks whether a 12-digit number could be a real Aadhaar number.

The last digit of an Aadhaar is worked out from the first 11 with a formula
called Verhoeff. If the last digit doesn't fit, the number is not an Aadhaar.
"""

# Verhoeff doesn't use normal adding. It "adds" two digits by looking them up here:
# COMBINE[3][4] is 2. Order matters (COMBINE[1][5] is 6, but COMBINE[5][1] is 9),
# and that is how it notices two swapped digits.
COMBINE = [
    [0, 1, 2, 3, 4, 5, 6, 7, 8, 9],
    [1, 2, 3, 4, 0, 6, 7, 8, 9, 5],
    [2, 3, 4, 0, 1, 7, 8, 9, 5, 6],
    [3, 4, 0, 1, 2, 8, 9, 5, 6, 7],
    [4, 0, 1, 2, 3, 9, 5, 6, 7, 8],
    [5, 9, 8, 7, 6, 0, 4, 3, 2, 1],
    [6, 5, 9, 8, 7, 1, 0, 4, 3, 2],
    [7, 6, 5, 9, 8, 2, 1, 0, 4, 3],
    [8, 7, 6, 5, 9, 3, 2, 1, 0, 4],
    [9, 8, 7, 6, 5, 4, 3, 2, 1, 0],
]

# Before combining, each digit is swapped for another one. Which row we use
# depends on the digit's position. After 8 positions the rows repeat.
SHUFFLE = [
    [0, 1, 2, 3, 4, 5, 6, 7, 8, 9],
    [1, 5, 7, 6, 2, 8, 3, 0, 9, 4],
    [5, 8, 0, 3, 7, 9, 6, 1, 4, 2],
    [8, 9, 1, 6, 0, 4, 3, 5, 2, 7],
    [9, 4, 5, 3, 1, 2, 6, 8, 7, 0],
    [4, 2, 8, 6, 5, 7, 3, 9, 0, 1],
    [2, 7, 9, 3, 8, 0, 6, 4, 1, 5],
    [7, 0, 4, 6, 9, 1, 3, 2, 5, 8],
]


def checksum(digits):
    """Runs the Verhoeff formula. The answer is 0 when the last digit fits."""
    result = 0
    # The formula works from right to left, so we reverse the digits.
    for position, digit in enumerate(reversed(digits)):
        shuffled = SHUFFLE[position % 8][int(digit)]
        result = COMBINE[result][shuffled]
    return result


def find_last_digit(digits):
    """Finds the digit to add at the end so that the number passes the check."""
    # There are only 10 possible digits, so trying each one is the simplest way.
    for last_digit in "0123456789":
        if checksum(digits + last_digit) == 0:
            return last_digit


def is_valid_aadhaar(number):
    """Says whether the number follows the Aadhaar rules.

    Pass digits only: remove spaces and dashes first.
    This can't tell whether the number was really given to someone.
    """
    if len(number) != 12 or not number.isdecimal():
        return False
    # Aadhaar numbers never start with 0 or 1.
    if int(number[0]) < 2:
        return False
    return checksum(number) == 0
