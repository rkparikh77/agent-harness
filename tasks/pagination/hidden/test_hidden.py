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
