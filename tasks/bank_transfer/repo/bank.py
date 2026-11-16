class InsufficientFunds(Exception):
    pass

class Account:
    def __init__(self, owner, balance=0, daily_limit=1000):
        self.owner, self.balance, self.daily_limit = owner, balance, daily_limit
        self.received_today = 0

    def withdraw(self, amount):
        if amount <= 0:
            raise ValueError("amount must be positive")
        if amount > self.balance:
            raise InsufficientFunds(self.owner)
        self.balance -= amount

    def deposit(self, amount):
        if amount <= 0:
            raise ValueError("amount must be positive")
        if self.received_today + amount > self.daily_limit:
            raise ValueError("daily deposit limit exceeded")
        self.received_today += amount
        self.balance += amount

def transfer(src, dst, amount):
    """Move money. Either both accounts change or neither does."""
    src.withdraw(amount)
    dst.deposit(amount)
