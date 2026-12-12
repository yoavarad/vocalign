"""One repair round for a line with no passing draft (ydk:req:translator/repair-round).

Uses the shared scorer; never imports a translator implementation.
"""

from collections.abc import Sequence

from vocalign.phonology.normalize import strip_punctuation
from vocalign.picker import Candidate, rank
from vocalign.scorer import LinePhonology, LineScore, Preset, SoftScoring, score_line
from vocalign.song import Song
from vocalign.translator import (
    FailingCandidate,
    RepairNote,
    SectionRequest,
    Translator,
    repair_seed,
)


def reasons(song: Song, score: LineScore, phonology: LinePhonology) -> tuple[str, ...]:
    """Say why a line fails, as short English sentences built from its LineScore."""
    found: list[str] = []
    if score.status == "unreadable":
        found.append("some words could not be read.")
    if score.syllable_count == "fail":
        delta = score.count_delta or 0
        if delta:
            noun = "syllable" if abs(delta) == 1 else "syllables"
            side = "many" if delta > 0 else "few"
            found.append(f"{abs(delta)} {noun} too {side}.")
        else:
            found.append("the syllables do not fit the melody.")
    if score.crossing_words:
        # A LineScore holds word positions only; the analyser gives their text.
        words = phonology.analyze_line(
            score.hebrew, song.pronunciation_overrides, score.line_id
        ).words
        named = ", ".join(
            strip_punctuation(words[i].written) for i in score.crossing_words
        )
        found.append(f"words crossing a phrase boundary: {named}.")
    strong = {
        c.word_index: strip_punctuation(c.word)
        for c in score.clashes
        if c.outcome == "fail"
    }
    if strong:
        found.append(f"words with a strong stress clash: {', '.join(strong.values())}.")
    found += [w.message for w in score.warnings if w.code == "kept_text_missing"]
    return tuple(found)


def repair_line(
    song: Song,
    line_id: str,
    drafted: Sequence[Candidate],
    request: SectionRequest,
    translator: Translator,
    soft: SoftScoring,
    phonology: LinePhonology,
    preset: Preset,
    seed: int,
    section_index: int,
    line_index: int,
    attempts: int,
    examples: int,
) -> tuple[list[Candidate], int]:
    """Ask for new lines until one passes or the attempts run out.

    Returns the scored repair lines and the number of attempts made; an unusable
    output (None) is an attempt with no line.
    """
    best = rank(drafted, examples)
    note = RepairNote(
        line_id=line_id,
        failing=tuple(
            FailingCandidate(hebrew=c.hebrew, reasons=reasons(song, c.score, phonology))
            for c in best
        ),
    )
    asked = request.model_copy(update={"repair": note})
    story = best[0].score.soft["story"] if best else 0.0
    assert isinstance(story, float)  # every draft is scored with the soft scorer
    repairs: list[Candidate] = []
    for attempt in range(1, attempts + 1):
        hebrew = translator.repair_line(
            asked, repair_seed(seed, section_index, line_index, attempt)
        )
        if hebrew is None:
            continue
        score = _with_story(
            score_line(song, line_id, hebrew, preset, phonology, soft), story
        )
        repairs.append(
            Candidate(
                line_id=line_id,
                hebrew=hebrew,
                source="repair",
                attempt=attempt,
                score=score,
            )
        )
        if score.status == "pass":
            return repairs, attempt
    return repairs, attempts


def _with_story(score: LineScore, story: float) -> LineScore:
    """Give a repair line a draft's story share so rank keys stay comparable."""
    penalty = round(score.soft_penalty + story, 9)
    return score.model_copy(
        update={
            "soft": {**score.soft, "story": story},
            "soft_penalty": penalty,
            "rank_key": (*score.rank_key[:3], penalty),
        }
    )
