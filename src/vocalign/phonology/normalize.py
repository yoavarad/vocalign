"""Line normalization before the tool call (ydk:req:phonology/line-call rules 1-2)."""

import re
import unicodedata

# Vowel and cantillation marks:
# U+0591-U+05BD, U+05BF, U+05C1-U+05C2, U+05C4-U+05C5, U+05C7.
_MARKS = re.compile("[\u0591-\u05bd\u05bf\u05c1\u05c2\u05c4\u05c5\u05c7]")
_MAQAF = "\u05be"
_HEBREW_LETTER = re.compile("[\u05d0-\u05ea]")


def strip_marks(text: str) -> str:
    """Remove vowel and cantillation marks; everything else stays."""
    return _MARKS.sub("", text)


def normalize_line(text: str) -> str:
    """Strip marks, maqaf to space, collapse spaces, drop tokens with no Hebrew letter.

    Punctuation attached to a word stays.
    """
    text = strip_marks(text).replace(_MAQAF, " ")
    return " ".join(token for token in text.split() if _HEBREW_LETTER.search(token))


def is_punctuation(char: str) -> bool:
    """True for any Unicode punctuation character."""
    return unicodedata.category(char).startswith("P")


def strip_punctuation(word: str) -> str:
    """Remove every punctuation character (the override-lookup key)."""
    return "".join(char for char in word if not is_punctuation(char))


def strip_attached_punctuation(word: str) -> str:
    """Remove punctuation at both ends of a word; inner marks such as geresh stay."""
    start, end = 0, len(word)
    while start < end and is_punctuation(word[start]):
        start += 1
    while end > start and is_punctuation(word[end - 1]):
        end -= 1
    return word[start:end]
