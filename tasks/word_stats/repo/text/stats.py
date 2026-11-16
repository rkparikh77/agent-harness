from collections import Counter
from .normalize import words

def top_words(text, n=3):
    """The n most common words as (word, count), most common first, ties alphabetical."""
    counts = Counter(words(text))
    return sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))[:n]
