from lru import LRUCache

def test_overwrite_refreshes():
    c = LRUCache(2); c.put("a", 1); c.put("b", 2)
    c.put("a", 10)          # updating a also makes it most recent
    c.put("c", 3)
    assert c.get("a") == 10 and c.get("b") is None and c.get("c") == 3

def test_long_sequence():
    c = LRUCache(3)
    for k in "abc": c.put(k, k)
    c.get("a"); c.get("b"); c.put("d", "d")
    assert c.get("c") is None and len(c) == 3
    c.get("a"); c.put("e", "e")
    assert c.get("b") is None and c.get("a") == "a"

def test_missing_default():
    assert LRUCache(1).get("x", 7) == 7
