"""English lyrics to syllables of IPA sounds."""

import re
from collections.abc import Callable
from dataclasses import dataclass

ONSETS = set(
    "P R,B R,T R,D R,K R,G R,F R,TH R,SH R,P L,B L,K L,G L,F L,S L,T W,D W,K W,"
    "G W,S W,TH W,P Y,B Y,K Y,F Y,M Y,V Y,HH Y,S P,S T,S K,S M,S N,S F,S P R,"
    "S P L,S T R,S K R,S K W,S P Y,S K Y".split(",")
)

# Two forms mean stressed, unstressed (stress digit 0).
IPA = {
    "AA": "ɑː", "AE": "æ", "AH": ("ʌ", "ə"), "AO": "ɔː", "AW": "aʊ", "AY": "aɪ",
    "B": "b", "CH": "tʃ", "D": "d", "DH": "ð", "EH": "ɛ", "ER": ("ɜː", "ɚ"),
    "EY": "eɪ", "F": "f", "G": "ɡ", "HH": "h", "IH": "ɪ", "IY": "iː", "JH": "dʒ",
    "K": "k", "L": "l", "M": "m", "N": "n", "NG": "ŋ", "OW": "oʊ", "OY": "ɔɪ",
    "P": "p", "R": "ɹ", "S": "s", "SH": "ʃ", "T": "t", "TH": "θ", "UH": "ʊ",
    "UW": "uː", "V": "v", "W": "w", "Y": "j", "Z": "z", "ZH": "ʒ",
}  # fmt: skip


@dataclass(frozen=True)
class Syllable:
    word: int
    label: str
    phones: tuple[str, ...]
    guessed: bool


def words(lyrics: str) -> list[str]:
    out = []
    for line in lyrics.removeprefix("﻿").splitlines():
        if re.fullmatch(r"\s*\[[^\]]*\]\s*", line):
            continue
        for token in re.split(r"[\s\-]+", line.replace("’", "'")):
            token = re.sub(r"^(?:[^\w']|_)+|(?:[^\w']|_)+$", "", token)
            if not any(c.isalnum() for c in token):
                continue
            if any(c.isdigit() for c in token):
                raise ValueError(f"write the number out as words: {token!r}")
            out.append(token)
    return out


def syllabify(arpabet: list[str]) -> list[list[str]]:
    vowels = [i for i, p in enumerate(arpabet) if p[-1].isdigit()]
    starts = [0]
    for previous, vowel in zip(vowels, vowels[1:]):
        start = previous + 1
        while start < vowel:
            onset = arpabet[start:vowel]
            if (len(onset) == 1 and onset[0] != "NG") or " ".join(onset) in ONSETS:
                break
            start += 1
        starts.append(start)
    return [arpabet[a:b] for a, b in zip(starts, [*starts[1:], len(arpabet)])]


def to_ipa(phone: str) -> str:
    ipa = IPA[phone.rstrip("012")]
    if isinstance(ipa, tuple):
        return ipa[phone.endswith("0")]
    return ipa


def syllables(
    lyrics: str,
    dictionary: dict[str, list[list[str]]],
    guess: Callable[[str], list[str]],
) -> list[Syllable]:
    out = []
    for index, word in enumerate(words(lyrics)):
        key = word.lower()
        found = dictionary.get(key) or dictionary.get(key.strip("'"))
        phones = found[0] if found else guess(word)
        if not phones:
            raise ValueError(f"no pronunciation for {word!r}")
        parts = syllabify(phones)
        out += [
            Syllable(
                index,
                f"{word} {number}/{len(parts)}",
                tuple(to_ipa(p) for p in part),
                not found,
            )
            for number, part in enumerate(parts, 1)
        ]
    return out
