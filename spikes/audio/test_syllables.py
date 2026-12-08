import pytest
from syllables import syllabify, syllables, to_ipa, words


def test_words_drop_tags_and_punctuation():
    text = (
        '﻿[verse]\r\n"Don’t forget me, " I beg\r\n\r\n[chorus]\r\nuh-oh?\r\n'
    )
    assert words(text) == ["Don't", "forget", "me", "I", "beg", "uh", "oh"]


def test_digits_are_refused_by_name():
    with pytest.raises(ValueError, match="22"):
        words("I was 22")


@pytest.mark.parametrize(
    ("phones", "expected"),
    [
        ("S EH1 T AH0 L D", "S EH1|T AH0 L D"),
        ("S AH1 M W AH2 N", "S AH1 M|W AH2 N"),
        ("OW1 V ER0", "OW1|V ER0"),
        ("M IH0 S T EY1 K S", "M IH0|S T EY1 K S"),
        ("S IH1 NG ER0", "S IH1 NG|ER0"),
        ("HH M", "HH M"),
    ],
)
def test_syllabify(phones, expected):
    assert "|".join(" ".join(s) for s in syllabify(phones.split())) == expected


def test_ipa_depends_on_stress():
    assert [to_ipa(p) for p in ["AH1", "AH0", "ER1", "ER0", "R", "G", "CH"]] == [
        "ʌ",
        "ə",
        "ɜː",
        "ɚ",
        "ɹ",
        "ɡ",
        "tʃ",
    ]


def test_syllables_label_lookup_and_guess():
    dictionary = {
        "settled": [["S", "EH1", "T", "AH0", "L", "D"]],
        "nothin": [["N", "AH1", "TH", "IH0", "N"]],
    }
    out = syllables("Settled nothin' zzq", dictionary, lambda w: ["Z", "IH1", "K"])
    assert [(s.word, s.label, s.guessed) for s in out] == [
        (0, "Settled 1/2", False),
        (0, "Settled 2/2", False),
        (1, "nothin' 1/2", False),
        (1, "nothin' 2/2", False),
        (2, "zzq 1/1", True),
    ]
    assert out[0].phones == ("s", "ɛ")
