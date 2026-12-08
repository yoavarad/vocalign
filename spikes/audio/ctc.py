"""CTC forced alignment and the Audacity label file. No model code here."""

from collections.abc import Callable
from pathlib import Path

import numpy as np
from syllables import Syllable

FRAME_SECONDS = 0.02
DOUBT_BELOW = 0.1


def forced_align(
    log_probs: np.ndarray, tokens: list[int], blank: int
) -> list[tuple[int, float]]:
    """Viterbi over the states blank, t1, blank, t2, ..., blank."""
    if not tokens:
        raise ValueError("no words to align")
    states = np.full(2 * len(tokens) + 1, blank)
    states[1::2] = tokens
    # Tokens may follow each other without a blank only when they differ.
    can_skip = np.zeros(len(states), dtype=bool)
    can_skip[3::2] = states[3::2] != states[1:-2:2]

    frames = len(log_probs)
    steps = np.zeros((frames, len(states)), dtype=np.int8)
    total = np.full(len(states), -np.inf)
    total[:2] = log_probs[0, states[:2]]
    options = np.full((3, len(states)), -np.inf)
    for t in range(1, frames):
        options[0] = total
        options[1, 1:] = total[:-1]
        options[2, 2:] = np.where(can_skip[2:], total[:-2], -np.inf)
        steps[t] = options.argmax(axis=0)
        total = options.max(axis=0) + log_probs[t, states]

    state = len(states) - 2 + int(total[-2:].argmax())
    if not np.isfinite(total[state]):
        raise ValueError("audio too short for these lyrics")

    first = [0] * len(tokens)
    emitted = [[] for _ in tokens]
    for t in range(frames - 1, -1, -1):
        if state % 2:
            token = state // 2
            first[token] = t
            emitted[token].append(log_probs[t, states[state]])
        state -= int(steps[t, state])
    return [(f, float(np.exp(e).mean())) for f, e in zip(first, emitted)]


def stitch(
    audio: np.ndarray,
    window_fn: Callable[[np.ndarray], np.ndarray],
    core: int = 320_000,
    context: int = 32_000,
    hop: int = 320,
) -> np.ndarray:
    """Run window_fn on overlapping windows and join the frames of their cores."""
    starts = list(range(0, len(audio), core))
    if len(starts) > 1 and len(audio) - starts[-1] < context:
        starts.pop()
    parts = []
    for a in starts:
        begin = max(0, a - context)
        last = a == starts[-1]
        out = window_fn(audio[begin:] if last else audio[begin : a + core + context])
        skip = (a - begin) // hop
        parts.append(out[skip:] if last else out[skip : skip + core // hop])
    return np.concatenate(parts)


def label_rows(
    syllables: list[Syllable], placed: list[tuple[int, float]]
) -> list[tuple[float, str]]:
    """One (start time, label) per syllable; placed has one entry per phone."""
    remaining = iter(placed)
    starts = []
    doubtful = set()
    for syllable in syllables:
        phones = [next(remaining) for _ in syllable.phones]
        starts.append(round(phones[0][0] * FRAME_SECONDS, 6))
        if syllable.guessed or np.mean([s for _, s in phones]) < DOUBT_BELOW:
            doubtful.add(syllable.word)
    return [
        (start, s.label + (" ?" if s.word in doubtful else ""))
        for start, s in zip(starts, syllables)
    ]


def write_labels(path: Path, rows: list[tuple[float, str]]) -> None:
    text = "".join(f"{start:.6f}\t{start:.6f}\t{label}\n" for start, label in rows)
    path.write_text(text, encoding="utf-8")
