from dates import days_between, is_leap

def test_same_month():
    assert days_between((2024, 3, 1), (2024, 3, 31)) == 30

def test_leap_feb():
    assert days_between((2024, 2, 1), (2024, 3, 1)) == 29

def test_1900_is_not_leap():
    assert not is_leap(1900)
    assert days_between((1900, 2, 1), (1900, 3, 1)) == 28
