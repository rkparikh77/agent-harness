class Cart:
    def __init__(self):
        self.items = []          # (name, unit_price, quantity)
        self.discount_pct = 0

    def add(self, name, price, qty=1):
        self.items.append((name, price, qty))

    def apply_discount(self, pct):
        if not 0 <= pct <= 100:
            raise ValueError("discount must be between 0 and 100")
        self.discount_pct = pct

    def subtotal(self):
        return sum(price * qty for _, price, qty in self.items)

    def total(self):
        # 20% off should mean paying 80%
        return round(self.subtotal() - self.discount_pct, 2)
