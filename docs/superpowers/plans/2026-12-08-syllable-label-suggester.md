# Syllable Label Suggester Implementation Plan

> **For agentic workers:** execute this through the YDK workflow (Stage 03), as one ydk task and one PR. This plan adds file, interface and test detail to it and does not replace it. Subagents may implement and review Tasks 1 to 3 inside that one ydk task.

**Goal:** `python spikes/audio/align.py <song folder>` writes an Audacity label file that suggests where every sung syllable starts.

**Architecture:** Lyrics become syllables of sounds (CMU dictionary, own syllable splitting). Demucs isolates the vocals, a phoneme CTC model scores them, and our own Viterbi pass places each sound in time. Pure logic is separate from model calls so it is tested without any model.

**Tech Stack:** Python 3.12, numpy, pytest, torch 2.11.0 (CUDA 12.8), transformers, demucs 4.1.0, julius, soundfile, cmudict, g2p-en.

**Spec:** `docs/specs/2026-12-08-syllable-label-suggester-design.md`

## Global Constraints

- Everything runs locally on Windows 11, RTX 4050 6 GB, Python 3.12.
- Audio, lyrics and label files are never committed.
- The tool writes `suggested.txt` and never writes `labels.txt`.
- A word that is guessed or poorly aligned is marked `?`; nothing is skipped silently.
- All code is in `spikes/audio/` (excluded from ruff and ty). Tests run with `python -m pytest spikes/audio -v`.
- Tests import neither torch, transformers, demucs, cmudict nor g2p-en.

## Review Focus

1. Lyrics with quotes, commas, curly apostrophes, hyphens, BOM or CRLF: same words, no stray tokens (Task 1).
2. A word with digits: error naming the word, not a missing syllable (Task 1).
3. Same sound twice in a row across words ("same me"): both placed, in order (Task 2).
4. Audio longer than one model window: times do not drift at window joins (Task 2).
5. Missing `song.wav` or `lyrics.txt`: clear message before any slow work (Task 3).

Not testable: lyrics that differ from what is sung (a missing repeat). The aligner still returns times; the user sees it as a run of `?` and wrong positions. The README must say this.

## Before Task 1

YDK Stage 02 and the start of Stage 03. A separate task keeps finishing this work from closing #7.

- [ ] Create the ydk task (dry run first with `--dry-run`):

```bash
ydk task create --story 2 --title "Syllable label suggester" \
  --spec-refs 2026-12-08-syllable-label-suggester-design.md \
  --description "Suggest syllable start labels for a song folder. Full steps: docs/superpowers/plans/2026-12-08-syllable-label-suggester.md" \
  --acceptance "Tests for syllable splitting and label writing pass" \
  --acceptance "suggested.txt for the practice song has one label per syllable, in time order, and imports into Audacity" \
  --acceptance "labels.txt is never written by the tool" \
  --test-strategy "python -m pytest spikes/audio -v, plus one real run on the practice song"
```

- [ ] Note on issue #7 that it now builds on the new task: `ydk task comment 7 "<new task id> delivers the aligner and suggested labels."`
- [ ] From the main checkout: `ydk task start <id>`. Work in the worktree it creates, and merge `worktree-syllable-label-design` into it so the design, ADR and this plan travel in the same PR.
- [ ] Post the plan to the task: `ydk task comment <id>` with the path of this file.

---

### Task 1: Lyrics to syllables

**Files:**
- Create: `spikes/audio/syllables.py`
- Test: `spikes/audio/test_syllables.py`

**Interfaces:**
- Produces:
  - `@dataclass(frozen=True) class Syllable: word: int; label: str; phones: tuple[str, ...]; guessed: bool`. `word` is the 0-based position of the word in the song, `phones` are IPA.
  - `words(lyrics: str) -> list[str]`
  - `syllabify(arpabet: list[str]) -> list[list[str]]`
  - `to_ipa(phone: str) -> str`
  - `syllables(lyrics: str, dictionary: dict[str, list[list[str]]], guess: Callable[[str], list[str]]) -> list[Syllable]`

- [ ] **Step 1: Write the failing tests**

```python
import pytest
from syllables import syllabify, syllables, to_ipa, words


def test_words_drop_tags_and_punctuation():
    text = (
        '\ufeff[verse]\r\n"Don\u2019t forget me, " I beg\r\n\r\n[chorus]\r\nuh-oh?\r\n'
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
```

- [ ] **Step 2: Run to verify failure**

Run: `python -m pytest spikes/audio -v`
Expected: collection error, `No module named 'syllables'`

- [ ] **Step 3: Implement the four functions in `spikes/audio/syllables.py`**

- `words`: strip a BOM, drop lines that are wholly `[...]`, turn `’` into `'`, split on whitespace and hyphens, strip leading and trailing characters that are not letters, digits or apostrophes, drop tokens with no letter or digit, raise `ValueError` for a token containing a digit.
- Dictionary lookup order: lowercase word, then lowercase word without leading and trailing apostrophes, then `guess(word)` with `guessed=True`. Take the first pronunciation. A guess that returns no phones raises `ValueError` naming the word.
- `syllabify`: one syllable per vowel (a phone ending in a stress digit); consonants between vowels give the following vowel the longest legal onset; leading consonants join the first syllable, trailing ones the last; no vowel means one syllable.

Legal onsets: any single consonant except `NG`, plus
`P R, B R, T R, D R, K R, G R, F R, TH R, SH R, P L, B L, K L, G L, F L, S L, T W, D W, K W, G W, S W, TH W, P Y, B Y, K Y, F Y, M Y, V Y, HH Y, S P, S T, S K, S M, S N, S F, S P R, S P L, S T R, S K R, S K W, S P Y, S K Y`.

ARPAbet to IPA (ignore the stress digit except where two forms are given as stressed/unstressed, unstressed meaning digit 0):
`AA ɑː, AE æ, AH ʌ/ə, AO ɔː, AW aʊ, AY aɪ, B b, CH tʃ, D d, DH ð, EH ɛ, ER ɜː/ɚ, EY eɪ, F f, G ɡ, HH h, IH ɪ, IY iː, JH dʒ, K k, L l, M m, N n, NG ŋ, OW oʊ, OY ɔɪ, P p, R ɹ, S s, SH ʃ, T t, TH θ, UH ʊ, UW uː, V v, W w, Y j, Z z, ZH ʒ`

- [ ] **Step 4: Run to verify pass**

Run: `python -m pytest spikes/audio -v`
Expected: all PASS

- [ ] **Step 5: Commit** `feat: split english lyrics into syllables of sounds`

---

### Task 2: Alignment and label file

**Files:**
- Create: `spikes/audio/ctc.py`
- Test: `spikes/audio/test_ctc.py`

**Interfaces:**
- Consumes: `Syllable` from Task 1.
- Produces:
  - `FRAME_SECONDS = 0.02`, `DOUBT_BELOW = 0.1`
  - `forced_align(log_probs: np.ndarray, tokens: list[int], blank: int) -> list[tuple[int, float]]`: `log_probs` is `(frames, vocabulary)`; one `(first_frame, score)` per token, `score` being the mean probability over the frames that emit it.
  - `stitch(audio: np.ndarray, window_fn: Callable[[np.ndarray], np.ndarray], core: int = 320_000, context: int = 32_000, hop: int = 320) -> np.ndarray`: runs `window_fn` (samples to `(frames, vocabulary)`) on overlapping windows and joins the core frames.
  - `label_rows(syllables: list[Syllable], placed: list[tuple[int, float]]) -> list[tuple[float, str]]`: `placed` has one entry per phone, flattened in syllable order.
  - `write_labels(path: Path, rows: list[tuple[float, str]]) -> None`

- [ ] **Step 1: Write the failing tests**

```python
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
```

- [ ] **Step 2: Run to verify failure**

Run: `python -m pytest spikes/audio -v`
Expected: collection error, `No module named 'ctc'`

- [ ] **Step 3: Implement in `spikes/audio/ctc.py`**

- `forced_align`: Viterbi over the states `blank, t1, blank, t2, ..., blank`. From one frame to the next a state stays, advances by one, or jumps by two from a token to the next token when the two tokens differ. Start in state 0 or 1, end in one of the last two. Vectorise over states; a song is about 14,000 frames and 2,500 states. Raise `ValueError("audio too short for these lyrics")` when no path exists.
- `stitch`: the window for core `[a, a + core)` is `audio[max(0, a - context) : a + core + context]`; keep output frames from `(a - window_start) // hop` for `core // hop` frames, and all remaining frames for the last window. A trailing core shorter than `context` is merged into the previous window.
- `label_rows`: time is `round(first_frame * FRAME_SECONDS, 6)`. A word is doubtful when any of its syllables is guessed or has a mean phone score below `DOUBT_BELOW`; every syllable of that word gets the suffix ` ?`.

- [ ] **Step 4: Run to verify pass**

Run: `python -m pytest spikes/audio -v`
Expected: all PASS

- [ ] **Step 5: Commit** `feat: align sounds to frames and write audacity labels`

---

### Task 3: Command and real run

**Files:**
- Create: `spikes/audio/align.py`, `spikes/audio/requirements.txt`, `spikes/audio/README.md`
- Modify: `docs/superpowers/plans/2026-12-05-step0-research.md` (Task 5, steps 2 and 3)
- Test: `spikes/audio/test_align.py`

**Interfaces:**
- Consumes: everything produced by Tasks 1 and 2.
- Produces: `main(argv: list[str] | None = None) -> int`, run as `python spikes/audio/align.py <song folder>`.

- [ ] **Step 1: Write the failing test**

```python
import pytest
from align import main


@pytest.mark.parametrize("present", [[], ["song.wav"], ["lyrics.txt"]])
def test_missing_input_stops_early(tmp_path, capsys, present):
    for name in present:
        (tmp_path / name).write_text("x", encoding="utf-8")
    assert main([str(tmp_path)]) == 1
    missing = {"song.wav", "lyrics.txt"} - set(present)
    err = capsys.readouterr().err
    assert all(name in err for name in missing)
```

- [ ] **Step 2: Run to verify failure**

Run: `python -m pytest spikes/audio -v`
Expected: collection error, `No module named 'align'`

- [ ] **Step 3: Implement `main` in `spikes/audio/align.py`**

Heavy imports go inside functions. Order:
1. Check `song.wav` and `lyrics.txt`; on failure print the missing names to stderr and return 1.
2. Read lyrics as `utf-8-sig`; build syllables with `cmudict.dict()` and a lazily created `g2p_en.G2p().predict` as the guess.
3. Separate: run `[sys.executable, "-m", "demucs", "-n", "htdemucs", "--two-stems", "vocals", "-o", <folder>/separated, <folder>/song.wav]` with `check=True`. Reuse `separated/htdemucs/song/vocals.wav` when it is newer than `song.wav`.
4. Load vocals with `soundfile`, average to mono, resample to 16 kHz with `julius.resample_frac`.
5. Model `facebook/wav2vec2-lv-60-espeak-cv-ft` through `Wav2Vec2ForCTC`, on CUDA when available, under `torch.inference_mode()`. Read `vocab.json` with `huggingface_hub.hf_hub_download` (the tokenizer would require espeak). Each window is normalised to zero mean and unit variance; return log-softmax; combine with `stitch`. Blank is the id of `<pad>`.
6. `forced_align`, `label_rows`, `write_labels(<folder>/suggested.txt, rows)`.
7. Print the output path, the syllable count and the number marked `?`. Return 0.

- [ ] **Step 4: Run to verify pass**

Run: `python -m pytest spikes/audio -v`
Expected: all PASS

- [ ] **Step 5: Write `requirements.txt`, then build the environment**

`requirements.txt` starts with `--extra-index-url https://download.pytorch.org/whl/cu128` and pins `torch==2.11.0+cu128`, `demucs==4.1.0`; the other packages (numpy, transformers, julius, soundfile, cmudict, g2p-en, huggingface-hub, pytest) are pinned to the versions that install.

```bash
uv venv C:/Users/yoava/Projects/vocalign/data/spikes/audio/venv --python 3.12
uv pip install --python C:/Users/yoava/Projects/vocalign/data/spikes/audio/venv -r spikes/audio/requirements.txt --index-strategy unsafe-best-match
C:/Users/yoava/Projects/vocalign/data/spikes/audio/venv/Scripts/python -c "import torch; print(torch.cuda.is_available())"
```

Expected: `True`

- [ ] **Step 6: Run on the practice song**

The song data exists only in the main checkout.

```bash
C:/Users/yoava/Projects/vocalign/data/spikes/audio/venv/Scripts/python spikes/audio/align.py C:/Users/yoava/Projects/vocalign/data/songs/someone_like_you_adele
```

Expected: exit 0 and a `suggested.txt` whose line count equals the printed syllable count, with start times never decreasing. Report the count marked `?` and the run time. If more than a third are marked, report the score distribution before changing `DOUBT_BELOW`.

- [ ] **Step 7: Write `README.md` and update the step 0 plan**

README: setup and run commands; in Audacity open `song.wav`, then File > Import > Labels > `suggested.txt`, drag, add or delete labels, File > Export > Export Labels as `labels.txt`; `lyrics.txt` must match what is sung, repeats included, and a long run of wrong `?` labels usually means it does not.

Step 0 plan, Task 5: step 2 becomes "the user corrects the suggested labels for a verse and a chorus and copies about 40 of them to `truth.txt`"; add that the measured error is optimistic and `audio.md` must say so; step 3 writes `suggested.txt`, not `pred.txt`.

- [ ] **Step 8: Commit** `feat: suggest syllable labels for a song folder`

## Complete the ydk task

- [ ] `ydk verify run --trigger pre-push` passes. It does not run the spike tests (no `tests/` folder), so also run `python -m pytest spikes/audio -v` and post the result with `ydk task comment <id>`.
- [ ] Independent review of the branch; fix critical findings.
- [ ] `ydk task done <id>` opens the PR. No manual PR. The user merges, then `ydk task close <id>`.

## After the run (user)

- [ ] Correct one section in Audacity and note the minutes it took. This decides whether a singing-trained aligner is tried next (ADR 0004).
