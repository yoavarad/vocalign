# ADR 0006: ReNikud as the Hebrew sound tool, with Phonikud and overrides as fallback

## Status
Accepted. Tool chosen 2026-12-08; fallback decided 2026-12-11.

## Context
Step 0 compared Phonikud and ReNikud on 108 words (`docs/research/phonology.md`). ReNikud scored higher (syllables 99.1% against 93.5%, stress 98.1% against 95.4%), with a model about 15 times smaller and inference about 9 times faster, but the gap is not statistically settled (sign test p = 0.18) and neither tool returns syllables, optional forms or prefix marks. Step 1 must pass a 50-line test before relying on either (ADR 0007).

## Decision
- ReNikud is the sound tool, called once per whole line on the CPU, behind a seam that a second adapter can fill.
- If ReNikud fails any bar of the 50-line test, the same test runs on Phonikud, with the same lines, rules and no overrides.
- If both fail, keep the one with more bars passed (tie: higher mean percentage), rely on per-word pronunciation overrides in the song model, and log the miss rates.

## Alternatives
- Phonikud first: lower measured accuracy, larger and slower.
- Both tools voting: two tools that disagree on 14 of 108 words would need a tie rule, and doubles the setup.
- Block step 1 until a tool passes: no third tool is known; overrides already exist for slang, names and homographs.

## Consequences
The Phonikud adapter is built only if triggered. Optional syllables and prefixes need vocalign's own rules, since ReNikud marks neither. Vowelled Hebrew for the lyrics sheet (step 5) still needs a source; that choice is made then. Pronunciation follows spoken usage, so context-dependent readings that differ from common speech are fixed with overrides.
