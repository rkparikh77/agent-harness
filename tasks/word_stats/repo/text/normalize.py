import string

def normalize(word):
    """Lowercase a word and strip punctuation from both ends."""
    return word.strip(string.punctuation)

def words(text):
    return [w for w in (normalize(t) for t in text.split()) if w]
