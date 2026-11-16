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
