from cart import Cart

def test_no_discount():
    c = Cart(); c.add("book", 10.0, 2)
    assert c.total() == 20.0

def test_twenty_percent_off():
    c = Cart(); c.add("book", 30.0, 2); c.apply_discount(20)
    assert c.total() == 48.0
