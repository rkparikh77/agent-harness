from text.stats import top_words

def test_case_insensitive():
    assert top_words("The cat. the dog! THE end", 1) == [("the", 3)]

def test_ties_alphabetical():
    assert top_words("b a b a c", 2) == [("a", 2), ("b", 2)]
