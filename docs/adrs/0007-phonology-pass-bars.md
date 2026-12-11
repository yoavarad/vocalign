# ADR 0007: Phonology pass bars: 95% for syllables, stress and optional-syllable sets

## Status
Accepted. Syllable and stress bars 2026-12-08; optional-syllable bar 2026-12-11 (replaces the 90% placeholder in `docs/research/phonology.md`).

## Context
The design required the sound tool to pass a test on about 50 hand-checked Hebrew lines, with the threshold set after research. Project rules require bars to be written down before measuring and never changed afterwards.

## Decision
On the 50-line test (about 270 words), the tool must reach at least 95% of words right on each of:
- syllables of the spoken form (count and vowels);
- stress (same syllable, counted from the start or the end);
- optional syllables: a word passes only if its set of allowed syllabifications equals the user's hand check. The measure counts words with more than one form in either answer (proposed population).
The user writes the hand check before seeing tool output; the test runs without overrides.

## Alternatives
- 90% for optional syllables (the step 0 placeholder): no measurement behind it; the user chose one bar for all three.
- Judging optional syllables per syllable rather than per word set: easier to pass, but a word with one wrong extra form still misleads the scorer.
- Counting all words in the optional measure: most words have one form, which would hide misses.

## Consequences
At 95% per measure and about 5.4 words per line, many lines can still hold one error, so overrides remain necessary. The exact-set rule makes over-offering forms costly; hataf vowels therefore get no rule in step 1 and come from overrides.
