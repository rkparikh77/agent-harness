import pytest
from bank import Account, transfer, InsufficientFunds

def test_ok():
    a, b = Account("a", 100), Account("b", 0)
    transfer(a, b, 40)
    assert (a.balance, b.balance) == (60, 40)

def test_insufficient():
    a, b = Account("a", 10), Account("b", 0)
    with pytest.raises(InsufficientFunds):
        transfer(a, b, 40)
    assert (a.balance, b.balance) == (10, 0)

def test_failed_deposit_refunds_sender():
    a, b = Account("a", 5000), Account("b", 0, daily_limit=100)
    with pytest.raises(ValueError):
        transfer(a, b, 500)
    assert a.balance == 5000
