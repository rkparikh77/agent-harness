from lru import LRUCache

def test_basic():
    c = LRUCache(2); c.put("a", 1); c.put("b", 2)
    assert c.get("a") == 1 and len(c) == 2

def test_read_refreshes():
    c = LRUCache(2); c.put("a", 1); c.put("b", 2)
    c.get("a")              # a is now the most recent
    c.put("c", 3)           # so b should go
    assert c.get("a") == 1
    assert c.get("b") is None
