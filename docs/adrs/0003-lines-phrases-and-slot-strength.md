# ADR 0003: Lines and phrases are separate; slots have three strength levels

## Status
Accepted, 2026-12-05.

## Context
Printed lyric lines and sung breaths often disagree, and not every syllable position cares equally about Hebrew stress.

## Decision
- A line (printed) carries meaning and rhyme. A phrase (sung run between pauses) is what no word may cross.
- Each slot is strong, normal or weak. Music decides, English stress is backup, hand override allowed.
- Stress is judged per word: a clash is an unstressed syllable on a stronger slot than the word's stressed syllable. Small function words and prefixes are neutral.

## Alternatives
- One unit for both: either words get cut by breaths, or rhyme and meaning units jump with pause detection.
- Two strength levels, or strength from English text only: too harsh, too loose, or blind to the melody.

## Consequences
The song format, checker and audio analysis all depend on this, so it is costly to change.
