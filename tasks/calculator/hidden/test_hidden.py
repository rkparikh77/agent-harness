import pytest
from calc import evaluate

def test_mixed():
    assert evaluate("10 - 4 / 2 + 3 * 2") == 14

def test_left_assoc():
    assert evaluate("100 / 10 / 5") == 2
    assert evaluate("10 - 3 - 2") == 5

def test_unary():
    assert evaluate("-2 * 3 + 10") == 4

def test_nested():
    assert evaluate("2 * (3 + 4 * (1 + 1))") == 22

def test_trailing():
    with pytest.raises(ValueError):
        evaluate("1 + 2 )")
