"""Checks the Aadhaar number rules. All numbers here are made up."""

import pytest

from shield.checksum import checksum, find_last_digit, is_valid_aadhaar

VALID = "234567890124"


def test_matches_a_published_example():
    # The standard example of the Verhoeff formula: 236 gets the last digit 3.
    assert find_last_digit("236") == "3"


# The last digits below come from python-stdnum, a separate library, so this checks
# our tables against someone else's work. Together the numbers use every table entry.
# They all start with 0 or 1, so none of them can be a real person's Aadhaar.
CHECKED_ELSEWHERE = [
    "004812695391", "143033473525", "087474528757", "096905509216",
    "161381924702", "136740147582", "170897851239", "189827766935",
    "017668210731", "049059005479", "107074032733", "014490381373",
    "046706977415",
]


@pytest.mark.parametrize("number", CHECKED_ELSEWHERE)
def test_agrees_with_another_library(number):
    assert find_last_digit(number[:-1]) == number[-1]
    # The right last digit must pass, and the other nine must fail.
    for digit in "0123456789":
        passes = checksum(number[:-1] + digit) == 0
        assert passes == (digit == number[-1])


def test_valid_number_is_accepted():
    assert is_valid_aadhaar(VALID)


def test_every_single_wrong_digit_is_caught():
    for position in range(12):
        for digit in "0123456789":
            changed = VALID[:position] + digit + VALID[position + 1 :]
            if changed != VALID:
                assert checksum(changed) != 0, changed


def test_every_swap_of_neighbours_is_caught():
    for i in range(11):
        swapped = VALID[:i] + VALID[i + 1] + VALID[i] + VALID[i + 2 :]
        assert checksum(swapped) != 0, swapped


@pytest.mark.parametrize("start", ["0", "1"])
def test_number_starting_with_0_or_1_is_refused(start):
    first_11 = start + "2345678901"
    number = first_11 + find_last_digit(first_11)
    assert checksum(number) == 0  # the last digit is right...
    assert not is_valid_aadhaar(number)  # ...but the start is not allowed


@pytest.mark.parametrize("bad", ["", "2363", VALID + "0", "2345 6789 0124", "23456789012X"])
def test_wrong_shape_is_refused(bad):
    assert not is_valid_aadhaar(bad)


def test_hindi_digits_work():
    assert is_valid_aadhaar("२३४५६७८९०१२४")
