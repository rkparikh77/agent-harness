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
