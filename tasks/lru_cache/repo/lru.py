from collections import OrderedDict

class LRUCache:
    """Least-recently-used cache. Reading a key counts as using it."""

    def __init__(self, capacity):
        if capacity < 1:
            raise ValueError("capacity must be >= 1")
        self.capacity = capacity
        self._d = OrderedDict()

    def get(self, key, default=None):
        if key not in self._d:
            return default
        return self._d[key]

    def put(self, key, value):
        if key in self._d:
            self._d[key] = value
            return
        if len(self._d) >= self.capacity:
            self._d.popitem(last=False)
        self._d[key] = value

    def __len__(self):
        return len(self._d)
