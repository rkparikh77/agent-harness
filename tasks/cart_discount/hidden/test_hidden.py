from cart import Cart

def test_ten_percent():
    c = Cart(); c.add("pen", 3.0, 10); c.apply_discount(10)
    assert c.total() == 27.0

def test_full_discount():
    c = Cart(); c.add("pen", 12.5, 4); c.apply_discount(100)
    assert c.total() == 0.0

def test_rounding():
    c = Cart(); c.add("gum", 0.99, 3); c.apply_discount(15)
    assert c.total() == 2.52
