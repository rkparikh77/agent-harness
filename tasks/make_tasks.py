"""Writes the benchmark: 8 tiny repos, each with one real bug.

Each task has
  repo/            what the agent sees: source + tests/test_visible.py (read-only)
  hidden/          extra tests the agent never sees, copied in only for grading

Hidden tests are what make the score honest. An agent that special-cases the
visible assertion passes its own test run and still fails here.

    python tasks/make_tasks.py     # regenerates everything under tasks/
"""
import os
import shutil
import textwrap

HERE = os.path.dirname(os.path.abspath(__file__))
TASKS = {}


def task(name, prompt, files, visible, hidden):
    TASKS[name] = (prompt, files, visible, hidden)


# 1 ---------------------------------------------------------------------------
task("cart_discount", "The shopping cart total is wrong when a discount code is used. Fix it.",
     {"cart.py": '''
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
        '''},
     '''
        from cart import Cart

        def test_no_discount():
            c = Cart(); c.add("book", 10.0, 2)
            assert c.total() == 20.0

        def test_twenty_percent_off():
            c = Cart(); c.add("book", 30.0, 2); c.apply_discount(20)
            assert c.total() == 48.0
     ''',
     '''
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
     ''')

# 2 ---------------------------------------------------------------------------
task("pagination", "The last page of results is missing items. Fix the paginator.",
     {"paginate.py": '''
        def page_count(n_items, per_page):
            """Number of pages needed to show n_items."""
            if per_page <= 0:
                raise ValueError("per_page must be positive")
            return n_items // per_page

        def get_page(items, page, per_page):
            """1-indexed page of items."""
            if page < 1 or page > max(page_count(len(items), per_page), 1):
                raise IndexError("page out of range")
            start = (page - 1) * per_page
            return items[start:start + per_page]
        '''},
     '''
        import pytest
        from paginate import page_count, get_page

        def test_exact_fit():
            assert page_count(20, 10) == 2

        def test_partial_last_page():
            assert page_count(21, 10) == 3
            assert get_page(list(range(21)), 3, 10) == [20]

        def test_out_of_range():
            with pytest.raises(IndexError):
                get_page(list(range(5)), 3, 5)
     ''',
     '''
        import pytest
        from paginate import page_count, get_page

        def test_counts():
            assert [page_count(n, 4) for n in (0, 1, 4, 5, 8, 9)] == [0, 1, 1, 2, 2, 3]

        def test_empty_first_page_ok():
            assert get_page([], 1, 10) == []

        def test_last_page_contents():
            assert get_page(list("abcdefg"), 2, 5) == ["f", "g"]

        def test_past_end():
            with pytest.raises(IndexError):
                get_page(list(range(7)), 3, 5)
     ''')

# 3 ---------------------------------------------------------------------------
task("lru_cache", "Our LRU cache evicts the wrong entry. Recently read keys should be kept.",
     {"lru.py": '''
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
        '''},
     '''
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
     ''',
     '''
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
     ''')

# 4 ---------------------------------------------------------------------------
task("intervals", "merge_intervals returns overlapping ranges for some inputs. Fix it.",
     {"intervals.py": '''
        def merge_intervals(intervals):
            """Merge overlapping or touching [start, end] ranges. Returns a sorted list."""
            if not intervals:
                return []
            out = [list(intervals[0])]
            for start, end in intervals[1:]:
                last = out[-1]
                if start <= last[1]:
                    last[1] = end
                else:
                    out.append([start, end])
            return out
        '''},
     '''
        from intervals import merge_intervals

        def test_sorted_input():
            assert merge_intervals([[1, 3], [2, 6], [8, 10]]) == [[1, 6], [8, 10]]

        def test_unsorted_input():
            assert merge_intervals([[8, 10], [1, 3], [2, 6]]) == [[1, 6], [8, 10]]
     ''',
     '''
        from intervals import merge_intervals

        def test_contained():
            assert merge_intervals([[1, 10], [2, 3]]) == [[1, 10]]

        def test_touching():
            assert merge_intervals([[1, 2], [2, 3]]) == [[1, 3]]

        def test_unsorted_contained():
            assert merge_intervals([[5, 6], [1, 10], [2, 3], [12, 13]]) == [[1, 10], [12, 13]]

        def test_input_not_mutated():
            data = [[3, 4], [1, 2]]
            merge_intervals(data)
            assert data == [[3, 4], [1, 2]]

        def test_empty():
            assert merge_intervals([]) == []
     ''')

# 5 ---------------------------------------------------------------------------
task("calculator", "The calculator gets operator precedence wrong: 2 + 3 * 4 should be 14.",
     {"calc/__init__.py": "from .evaluate import evaluate\n",
      "calc/tokens.py": '''
        def tokenize(expr):
            """'12+3*(4-1)' -> [12.0, '+', 3.0, '*', '(', 4.0, '-', 1.0, ')']"""
            out, i = [], 0
            while i < len(expr):
                ch = expr[i]
                if ch.isspace():
                    i += 1
                elif ch.isdigit() or ch == ".":
                    j = i
                    while j < len(expr) and (expr[j].isdigit() or expr[j] == "."):
                        j += 1
                    out.append(float(expr[i:j]))
                    i = j
                elif ch in "+-*/()":
                    out.append(ch)
                    i += 1
                else:
                    raise ValueError(f"unexpected character {ch!r}")
            return out
        ''',
      "calc/evaluate.py": '''
        from .tokens import tokenize

        class _Parser:
            def __init__(self, tokens):
                self.toks, self.i = tokens, 0

            def peek(self):
                return self.toks[self.i] if self.i < len(self.toks) else None

            def take(self):
                tok = self.peek()
                self.i += 1
                return tok

            def expr(self):
                # lowest precedence: + and -
                value = self.term()
                while self.peek() in ("+", "-", "*", "/"):
                    op = self.take()
                    rhs = self.term()
                    if op == "+": value += rhs
                    elif op == "-": value -= rhs
                    elif op == "*": value *= rhs
                    else: value /= rhs
                return value

            def term(self):
                # should handle * and / before returning to expr
                return self.factor()

            def factor(self):
                tok = self.take()
                if tok == "(":
                    value = self.expr()
                    if self.take() != ")":
                        raise ValueError("missing )")
                    return value
                if tok == "-":
                    return -self.factor()
                if isinstance(tok, float):
                    return tok
                raise ValueError(f"unexpected token {tok!r}")

        def evaluate(expr):
            p = _Parser(tokenize(expr))
            value = p.expr()
            if p.peek() is not None:
                raise ValueError("trailing input")
            return value
        '''},
     '''
        from calc import evaluate

        def test_add():
            assert evaluate("1 + 2") == 3

        def test_precedence():
            assert evaluate("2 + 3 * 4") == 14

        def test_parens():
            assert evaluate("(2 + 3) * 4") == 20
     ''',
     '''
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
     ''')

# 6 ---------------------------------------------------------------------------
task("bank_transfer", "A failed transfer still takes money out of the sender's account. Fix it.",
     {"bank.py": '''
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
        '''},
     '''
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
     ''',
     '''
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
     ''')

# 7 ---------------------------------------------------------------------------
task("word_stats", "top_words counts 'The' and 'the' as different words and keeps punctuation. "
                   "The bug is somewhere in the text package.",
     {"text/__init__.py": "",
      "text/normalize.py": '''
        import string

        def normalize(word):
            """Lowercase a word and strip punctuation from both ends."""
            return word.strip(string.punctuation)

        def words(text):
            return [w for w in (normalize(t) for t in text.split()) if w]
        ''',
      "text/stats.py": '''
        from collections import Counter
        from .normalize import words

        def top_words(text, n=3):
            """The n most common words as (word, count), most common first, ties alphabetical."""
            counts = Counter(words(text))
            return sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))[:n]
        '''},
     '''
        from text.stats import top_words

        def test_case_insensitive():
            assert top_words("The cat. the dog! THE end", 1) == [("the", 3)]

        def test_ties_alphabetical():
            assert top_words("b a b a c", 2) == [("a", 2), ("b", 2)]
     ''',
     '''
        from text.normalize import normalize, words
        from text.stats import top_words

        def test_normalize():
            assert normalize("Hello,") == "hello"
            assert normalize("'Quoted'") == "quoted"

        def test_inner_punctuation_kept():
            assert words("Don't stop") == ["don't", "stop"]

        def test_only_punctuation_dropped():
            assert words("wait -- what?!") == ["wait", "what"]

        def test_top():
            assert top_words("A a B b b C", 2) == [("b", 3), ("a", 2)]
     ''')

# 8 ---------------------------------------------------------------------------
task("leap_year", "days_between gives the wrong answer for ranges that cross February 1900 or 2000.",
     {"dates.py": '''
        DAYS = [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]

        def is_leap(year):
            return year % 4 == 0

        def days_in_month(year, month):
            if month == 2 and is_leap(year):
                return 29
            return DAYS[month - 1]

        def day_number(year, month, day):
            """Days since 0001-01-01."""
            n = 0
            for y in range(1, year):
                n += 366 if is_leap(y) else 365
            for m in range(1, month):
                n += days_in_month(year, m)
            return n + day - 1

        def days_between(a, b):
            """a and b are (year, month, day). Result is positive when b is later."""
            return day_number(*b) - day_number(*a)
        '''},
     '''
        from dates import days_between, is_leap

        def test_same_month():
            assert days_between((2024, 3, 1), (2024, 3, 31)) == 30

        def test_leap_feb():
            assert days_between((2024, 2, 1), (2024, 3, 1)) == 29

        def test_1900_is_not_leap():
            assert not is_leap(1900)
            assert days_between((1900, 2, 1), (1900, 3, 1)) == 28
     ''',
     '''
        import datetime
        from dates import days_between, is_leap

        def test_rules():
            assert [is_leap(y) for y in (1600, 1700, 1800, 1900, 2000, 2023, 2024, 2100)] == \\
                   [True, False, False, False, True, False, True, False]

        def test_against_stdlib():
            pairs = [((1899, 12, 31), (1900, 12, 31)), ((1999, 1, 1), (2001, 1, 1)),
                     ((1776, 7, 4), (2026, 7, 4)), ((2100, 2, 28), (2100, 3, 1))]
            for a, b in pairs:
                assert days_between(a, b) == (datetime.date(*b) - datetime.date(*a)).days

        def test_negative():
            assert days_between((2024, 3, 1), (2024, 2, 1)) == -29
     ''')


def write(path, body):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        f.write(textwrap.dedent(body).lstrip("\n"))


if __name__ == "__main__":
    for name, (prompt, files, visible, hidden) in TASKS.items():
        d = os.path.join(HERE, name)
        shutil.rmtree(d, ignore_errors=True)
        for rel, body in files.items():
            write(os.path.join(d, "repo", rel), body)
        write(os.path.join(d, "repo", "tests", "test_visible.py"), visible)
        write(os.path.join(d, "hidden", "test_hidden.py"), hidden)
        write(os.path.join(d, "task.md"), prompt + "\n")
    print(f"wrote {len(TASKS)} tasks")
