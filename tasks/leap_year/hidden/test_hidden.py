import datetime
from dates import days_between, is_leap

def test_rules():
    assert [is_leap(y) for y in (1600, 1700, 1800, 1900, 2000, 2023, 2024, 2100)] == \
           [True, False, False, False, True, False, True, False]

def test_against_stdlib():
    pairs = [((1899, 12, 31), (1900, 12, 31)), ((1999, 1, 1), (2001, 1, 1)),
             ((1776, 7, 4), (2026, 7, 4)), ((2100, 2, 28), (2100, 3, 1))]
    for a, b in pairs:
        assert days_between(a, b) == (datetime.date(*b) - datetime.date(*a)).days

def test_negative():
    assert days_between((2024, 3, 1), (2024, 2, 1)) == -29
