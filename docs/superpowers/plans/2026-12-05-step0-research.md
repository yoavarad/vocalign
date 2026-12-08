# Step 0: Research Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make the choices that step 1 depends on (local model, Hebrew sound tool, karaoke format) and learn how large the audio alignment error is.

**Architecture:** Reading plus throwaway spikes. Each task ends in a short findings file under `docs/research/` with a clear recommendation. Spike code lives in `spikes/<name>/`, has no tests, and is never imported by later product code.

**Tech Stack:** Python 3.12, one virtual environment per spike (`spikes/<name>/.venv`), NVIDIA RTX 4050 6 GB.

**Spec:** `docs/specs/2026-12-05-song-translation-design.md` (read with `CONTEXT.md`).

## Global Constraints

- Everything runs locally; no lyrics or audio are sent to any outside service.
- Song audio, lyrics and anything derived from them stay under `data/` (ignored by git). Findings files contain measurements, not lyrics.
- Outside requests carry no personal details.
- Spikes are labeled throwaway.
- Every claim in a findings file is marked **verified** (read in the source or measured here) or **unverified**.
- Downloads: report the size before downloading a model.
- Commit only after the user agrees to committing; commit steps are one per task.

## Review Focus

- A chorus printed once in the lyrics but sung three times: alignment should report the mismatch, not silently stretch words (Task 5).
- Backing vocals or reverb left after separation: error is reported per section, not only as one median (Task 5).
- Hebrew with nikud split into syllables: displays right to left with marks attached to their letters (Task 4).
- Slang and words with optional syllables: sound tool's failures are listed, not averaged away (Task 3).
- A model that fits in 6 GB alone but not with the per-word check running: memory and speed are measured together (Task 2).

---

### Task 1: Read the papers

**Files:**
- Modify: `docs/research/related-work.md`
- Create: `docs/research/papers.md`

**Interfaces:**
- Produces: per paper, the method, metrics with exact definitions, numbers, and what we reuse; later tasks and the step 1 scorer rely on the metric definitions.

- [ ] **Step 1:** Read in full GagaST, Songs Across Borders, MAVL, the computational evaluation framework, the K-pop paper, Phonikud and ReNikud (links in `related-work.md`).
- [ ] **Step 2:** Search for the open gaps listed in `related-work.md`, including Israeli translation-studies work on Hebrew song translation.
- [ ] **Step 3:** Write `papers.md`: one section per paper, then "Metrics we adopt" (formula for each metric in the design's research track that has one) and "Baselines available".
- [ ] **Step 4: Check:** every paper in Step 1 has a section marked verified or says why it could not be read; the Hebrew gap is stated as confirmed or not, with the searches used.
- [ ] **Step 5: Commit** `docs: add paper notes`

### Task 2: Compare local models

**Files:**
- Create: `spikes/models/compare.py`, `spikes/models/requirements.txt`, `docs/research/models.md`

**Interfaces:**
- Produces: recommended model id, quantization, runtime library, tokens per second, peak GPU memory.

- [ ] **Step 1:** Confirm on the publisher's pages the exact ids, licenses and download sizes of Dicta-LM 3.0 1.7B and DictaLM 2.0 7B (4-bit). Choose a runtime that works on Windows and allows intervening during writing.
- [ ] **Step 2:** Write `compare.py`: same 5 invented English lines (not from a copyrighted song) with target syllable counts, 20 candidates per line per model, saving outputs under `data/spikes/models/`.
- [ ] **Step 3:** Measure tokens per second and peak GPU memory, plain and with a per-word callback that runs the Hebrew sound tool on the CPU.
- [ ] **Step 4:** Give the user 10 candidates per model, unlabeled and shuffled, to rate natural / unnatural.
- [ ] **Step 5: Check:** `models.md` has a table with both models: memory, speed plain, speed with callback, share natural, share with correct syllable count (hand-counted on the 10 rated), and a recommendation.
- [ ] **Step 6: Commit** `docs: add local model comparison`

### Task 3: Choose the Hebrew sound tool

**Files:**
- Create: `spikes/phonology/try_tools.py`, `spikes/phonology/requirements.txt`, `data/spikes/phonology/lines.txt`, `docs/research/phonology.md`

**Interfaces:**
- Produces: chosen tool, what it returns (syllables, stress, optional syllables), and the pass threshold for the 50-line test in step 1.

- [ ] **Step 1:** Install Phonikud and, if released and runnable, ReNikud.
- [ ] **Step 2:** Write 20 Hebrew lines covering everyday lyric, slang, names, vocal shva, hataf vowels and final furtive patah (*ruach*).
- [ ] **Step 3:** Run each tool; the user confirms or corrects syllables and stress per word.
- [ ] **Step 4: Check:** `phonology.md` reports word accuracy for syllables and for stress per tool, lists every failure by category, states whether optional syllables are exposed, and proposes the step 1 threshold.
- [ ] **Step 5: Commit** `docs: add Hebrew sound tool choice`

### Task 4: Choose the karaoke format

**Files:**
- Create: `spikes/karaoke/make_samples.py`, `docs/research/karaoke.md`

**Interfaces:**
- Produces: chosen format and player, and the fields needed per syllable.

- [ ] **Step 1:** Write `make_samples.py`: one invented vowelled Hebrew line split into syllables with made-up timings and a silent audio file, exported as UltraStar `.txt`, enhanced LRC, and ASS with `\k` tags, under `data/spikes/karaoke/`.
- [ ] **Step 2:** The user opens each in a player (UltraStar Deluxe, an LRC player, mpv) and sends a screenshot.
- [ ] **Step 3: Check:** `karaoke.md` records for each: right-to-left order correct, nikud attached, highlight moves syllable by syllable in the right direction, ease of setup for family; then a recommendation.
- [ ] **Step 4: Commit** `docs: add karaoke format choice`

### Task 5: Audio alignment test on one song

Needs from the user: one practice song (audio file and lyrics text) in `data/songs/<name>/`.

**Files:**
- Create: `spikes/audio/align.py`, `spikes/audio/requirements.txt`, `docs/research/audio.md`

**Interfaces:**
- Produces: median and 90th percentile syllable onset error in milliseconds, per section; tools used; estimate of hand-fixing minutes.

- [ ] **Step 1: Set the limit before measuring:** median syllable onset error at most 150 ms (proposed). Record it in `audio.md`.
- [ ] **Step 2:** `spikes/audio/align.py` (the label suggester) writes `data/songs/<name>/suggested.txt`. The user corrects it in Audacity and exports it as `data/songs/<name>/labels.txt`. Because the true onsets are corrected suggestions, the measured error is optimistic, and `audio.md` must say so.
- [ ] **Step 3:** `spikes/audio/evaluate.py` writes predicted onsets to `data/spikes/audio/pred.txt`. Pitch extraction is not part of the suggester.
- [ ] **Step 4:** `evaluate.py` compares `pred.txt` with `labels.txt`; note any printed lines whose repeats do not match the audio.
- [ ] **Step 5: Check:** `audio.md` has median and 90th percentile per section, pass or fail against the limit, listening notes on separation quality and pitch, and what would need hand-fixing.
- [ ] **Step 6: Commit** `docs: add audio alignment findings`

---

**Order:** Task 1 first. Tasks 3 and 4 can run beside it. Task 2 after Task 3. Task 5 as soon as the song is provided.

**Step 0 is done when** the five findings files exist and the user has accepted the model, sound tool and karaoke choices. Next: YDK component specs and spec check, then the step 1 plan.
