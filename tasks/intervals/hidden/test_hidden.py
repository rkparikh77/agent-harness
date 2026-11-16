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
