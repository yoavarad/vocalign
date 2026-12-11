"""Rules on a word's forms: overrides, optional syllables, prefixes, rhyme sound.

Implements hebrew-phonology.md#analysing-a-line steps 3, 5, 6 and 7.
"""

from vocalign.phonology.entities import RhymeSound, Suffix, Syllable, WordForm
from vocalign.phonology.syllables import AFFRICATES, STRESS, VOWELS
from vocalign.song import PronunciationOverride

PREFIX_LETTERS = frozenset("והבכלמש")
FURTIVE_LETTERS = frozenset("חע")
GLOTTAL_STOP = chr(0x0294)
CHI = chr(0x03C7)
FURTIVE_SYLLABLES = ("a" + CHI, "a" + GLOTTAL_STOP)
NO_SHVA_CONSONANTS = (GLOTTAL_STOP, "h")
# (spelling, sound, suffix) per ydk:req:scorer/rhyme-grade.
SUFFIXES: tuple[tuple[str, str, Suffix], ...] = (
    ("ים", "im", "im"),
    ("ות", "ot", "ot"),
    ("ות", "ut", "ut"),
    ("תי", "ti", "ti"),
    ("נו", "nu", "nu"),
    ("תם", "tem", "tem"),
    ("תן", "ten", "ten"),
    ("ית", "it", "it"),
)


def _onset(phonemes: str) -> str:
    """Consonants before the first vowel."""
    end = next((i for i, c in enumerate(phonemes) if c in VOWELS), len(phonemes))
    return phonemes[:end]


def _one_consonant(sounds: str) -> bool:
    return (len(sounds) == 1 and sounds not in VOWELS) or sounds in AFFRICATES


def _furtive_patah(form: WordForm) -> WordForm | None:
    """Rule 1: merge a final onsetless a + chi or glottal stop into the one before."""
    if len(form.syllables) < 2 or form.syllables[-1].phonemes not in FURTIVE_SYLLABLES:
        return None
    *rest, before, last = form.syllables
    merged = Syllable(
        phonemes=before.phonemes + last.phonemes,
        stressed=before.stressed or last.stressed,
        prefix=False,
    )
    return WordForm(
        syllables=[*rest, merged], optional_dropped=form.optional_dropped + 1
    )


def _vocal_shva(form: WordForm) -> WordForm | None:
    """Rule 2: drop an unstressed initial consonant + e before a single consonant."""
    if len(form.syllables) < 2:
        return None
    first, second, *rest = form.syllables
    consonant = first.phonemes.removesuffix("e")
    onset = _onset(second.phonemes)
    if (
        first.stressed
        or not first.phonemes.endswith("e")
        or not _one_consonant(consonant)
        or consonant in NO_SHVA_CONSONANTS
        or not _one_consonant(onset)
        or onset == consonant
    ):
        return None
    joined = Syllable(
        phonemes=consonant + second.phonemes, stressed=second.stressed, prefix=False
    )
    return WordForm(
        syllables=[joined, *rest], optional_dropped=form.optional_dropped + 1
    )


def optional_forms(spoken: WordForm, normalized: str) -> list[WordForm]:
    """Spoken form, then rule 1, rule 2, both (ydk:req:phonology/optional-syllables)."""
    furtive = _furtive_patah(spoken) if normalized[-1:] in FURTIVE_LETTERS else None
    shva = _vocal_shva(spoken)
    both = _vocal_shva(furtive) if furtive and shva else None
    return [form for form in (spoken, furtive, shva, both) if form is not None]


def override_forms(override: PronunciationOverride) -> list[WordForm]:
    """Parse override forms (dotted syllables, stress mark); first is spoken."""
    parsed = [
        [
            Syllable(
                phonemes=part.replace(STRESS, ""), stressed=STRESS in part, prefix=False
            )
            for part in form.split(".")
        ]
        for form in override.forms
    ]
    spoken_count = len(parsed[0])
    return [
        WordForm(syllables=s, optional_dropped=max(0, spoken_count - len(s)))
        for s in parsed
    ]


def mark_prefix(
    forms: list[WordForm], normalized: str, prefix_syllable: bool | None
) -> list[WordForm]:
    """Set the first syllable's prefix flag (ydk:req:phonology/prefix-syllable).

    forms[0] must be the spoken form. prefix_syllable, when not None, comes from
    an override and replaces the rule.
    Either way, no separate prefix syllable exists (so none is marked) in a
    one-syllable form or in a form whose first syllable differs from the spoken
    form's, i.e. the prefix vowel was dropped and merged into the next syllable.
    """
    spoken_first = forms[0].syllables[0].phonemes
    marked = []
    for form in forms:
        first, *rest = form.syllables
        is_prefix = (
            len(form.syllables) >= 2
            and first.phonemes == spoken_first
            and (
                prefix_syllable
                if prefix_syllable is not None
                else normalized[:1] in PREFIX_LETTERS and not first.stressed
            )
        )
        marked.append(
            WordForm(
                syllables=[first.model_copy(update={"prefix": is_prefix}), *rest],
                optional_dropped=form.optional_dropped,
            )
        )
    return marked


def rhyme_sound(spoken: WordForm, normalized: str) -> RhymeSound:
    """Rhyme sound of the spoken form (ydk:entity:phonology/RhymeSound)."""
    syllables = spoken.syllables
    k = next(i for i, s in enumerate(syllables) if s.stressed)
    onset = _onset(syllables[k].phonemes)
    tail = syllables[k].phonemes[len(onset) :] + "".join(
        s.phonemes for s in syllables[k + 1 :]
    )
    previous = syllables[k - 1].phonemes if k else ""
    sound = "".join(s.phonemes for s in syllables)
    return RhymeSound(
        tail=tail,
        onset=onset,
        previous_vowel=next((c for c in previous if c in VOWELS), ""),
        open=len(tail) == 1 and tail in VOWELS,
        suffix=next(
            (
                suffix
                for spelling, sounds, suffix in SUFFIXES
                if normalized.endswith(spelling) and sound.endswith(sounds)
            ),
            None,
        ),
    )
