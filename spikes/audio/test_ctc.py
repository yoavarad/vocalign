import numpy as np
import pytest
from ctc import forced_align, label_rows, stitch, write_labels
from syllables import Syllable


def emissions(path, size=4):
    probs = np.full((len(path), size), 0.01)
    probs[np.arange(len(path)), path] = 0.97
    return np.log(probs)


def test_align_finds_first_frames():
    placed = forced_align(emissions([0, 0, 1, 1, 0, 2, 0]), [1, 2], blank=0)
    assert [f for f, _ in placed] == [2, 5]
    assert all(score > 0.9 for _, score in placed)


def test_repeated_token_is_placed_twice():
    placed = forced_align(emissions([1, 1, 0, 1, 0]), [1, 1], blank=0)
    assert [f for f, _ in placed] == [0, 3]


def test_unheard_token_scores_low():
    placed = forced_align(emissions([0, 1, 0, 0]), [1, 3], blank=0)
    assert placed[1][1] < 0.1


def test_too_short_audio_is_refused():
    with pytest.raises(ValueError, match="too short"):
        forced_align(emissions([1, 0]), [1, 1], blank=0)


def test_stitch_keeps_frame_positions():
    audio = np.arange(1000, dtype=np.float32)

    def window_fn(chunk):
        return chunk[: len(chunk) // 10 * 10 : 10, None]

    out = stitch(audio, window_fn, core=300, context=50, hop=10)
    assert out[:, 0].tolist() == list(range(0, 1000, 10))


def test_rows_start_at_first_phone_and_mark_whole_word():
    syls = [
        Syllable(0, "settled 1/2", ("s", "ɛ"), False),
        Syllable(0, "settled 2/2", ("t",), False),
        Syllable(1, "zzq 1/1", ("z",), True),
        Syllable(2, "down 1/1", ("d",), False),
    ]
    placed = [(10, 0.9), (15, 0.9), (20, 0.01), (30, 0.9), (40, 0.9)]
    assert label_rows(syls, placed) == [
        (0.2, "settled 1/2 ?"),
        (0.4, "settled 2/2 ?"),
        (0.6, "zzq 1/1 ?"),
        (0.8, "down 1/1"),
    ]


def test_label_file_format(tmp_path):
    path = tmp_path / "suggested.txt"
    write_labels(path, [(0.2, "settled 1/2"), (1.5, "down 1/1 ?")])
    assert path.read_text(encoding="utf-8") == (
        "0.200000\t0.200000\tsettled 1/2\n1.500000\t1.500000\tdown 1/1 ?\n"
    )


def test_no_tokens_is_refused():
    with pytest.raises(ValueError, match="no words to align"):
        forced_align(emissions([0, 0]), [], blank=0)
