import pytest
from bank import Account, transfer

def test_limit_state_untouched():
    a, b = Account("a", 5000), Account("b", 0, daily_limit=100)
    with pytest.raises(ValueError):
        transfer(a, b, 500)
    assert (a.balance, b.balance, b.received_today) == (5000, 0, 0)
    transfer(a, b, 100)
    assert (a.balance, b.balance) == (4900, 100)

def test_negative_amount():
    a, b = Account("a", 50), Account("b", 0)
    with pytest.raises(ValueError):
        transfer(a, b, -5)
    assert (a.balance, b.balance) == (50, 0)

def test_error_type_preserved():
    a, b = Account("a", 500), Account("b", 0, daily_limit=10)
    with pytest.raises(ValueError, match="daily deposit limit"):
        transfer(a, b, 50)
