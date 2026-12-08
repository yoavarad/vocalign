# Syllable label suggester (design)

Status: approved 2026-12-08. Small change to step 0.5 (issue #7).
Items marked **(proposed)** were filled in by the assistant and can be overruled.

## Intent

A model suggests where each sung English syllable starts; the user only corrects the suggestions. Labels make a song usable (slot timing, karaoke), and this must stay cheap for every new song.

## Goals

- Input: a song folder with `song.wav` and `lyrics.txt`.
- Output: an Audacity label file with one label per syllable, in lyric order.
- Works on any song folder, not only the practice song.

## Non-goals

- An own label editor. Fixing happens in Audacity.
- Pitch extraction (a later part of issue #7).
- Training or fine-tuning a model.
- A fixed accuracy target for the suggestions.

## Anti-goals

- Overwriting labels the user has fixed.
- Silently skipping or guessing: a word that could not be aligned or looked up must be visible.

## Constraints

- Windows 11, RTX 4050 Laptop GPU with 6 GB, Python 3.12, everything local.
- Audio, lyrics and label files stay uncommitted.

## Approaches

| Approach | For | Against |
|---|---|---|
| A. Align word sounds to the separated vocals | Real timing inside words and held notes | Speech-trained model, accuracy on singing unknown |
| B. Align words, then split each word | Least code | Times inside a word are guesses |
| C. Singing-trained aligner (SOFA) | May need fewer fixes | More setup; no good English model confirmed |

**Chosen: A** (user). If fixing takes too long, try C behind the same label file (ADR 0004).

## How it works

1. Separate vocals from backing with Demucs.
2. Read `lyrics.txt`, ignoring `[section]` tags. The text must match what is sung, repeats included.
3. Look up each word's sounds in the CMU pronouncing dictionary; a fallback predicts words it lacks **(proposed)**. The dictionary gives no syllable breaks, so they are derived from the sounds: one syllable per vowel, consonants joining the following vowel where English allows **(proposed)**.
4. Force-align the sounds to the vocals. A syllable starts where its first sound starts.
5. Write `suggested.txt` in the song folder: tab-separated start, end, label, with start equal to end. The label is the word and syllable position, such as `settled 2/2` **(proposed)**. Words that were guessed or aligned poorly are marked with `?` **(proposed)**.

The user imports `suggested.txt` into Audacity, drags, adds or deletes labels, and exports to `labels.txt`. The tool never writes `labels.txt`.

## Effect on issue #7

- The practice song's true onsets in `labels.txt` come from corrected suggestions, not blind marking (user's choice).
- The measured onset error is therefore optimistic: small errors the user does not notice stay in. `docs/research/audio.md` must say so next to the numbers.

## Done when

- Tests pass for syllable splitting and label file writing.
- On the practice song, `suggested.txt` has one label per syllable of `lyrics.txt`, with start times in order, and imports into Audacity.
- The user has corrected one section and noted how long it took.

## Left to the builder

Code goes in `spikes/audio/`. The phone-level alignment model and library, the fallback for unknown words, and the threshold for the `?` mark.
