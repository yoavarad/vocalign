# ADR 0009: Hand-check forms suggested by Claude, then reviewed by the user

## Status
Accepted 2026-12-11. Amends rule 3 of ydk:req:phonology/hand-check-protocol and the "user writes the hand check" sentence of ADR 0007.

## Context
The protocol had the user type every word's allowed forms (291 words) before seeing any tool output. The user found this too much manual work and asked for suggested forms to review instead. Whatever suggests the forms must not be the tool under test: forms pre-filled by ReNikud or by vocalign's phonology would make the accuracy test compare the tool with itself.

## Decision
Claude writes the suggested forms by reading the approved lines and applying the phonology rules by hand, without running any sound tool on the lines. The user reviews and corrects them before any tool output is seen. The reviewed forms are the answer key. The pass bars of ADR 0007 are unchanged.

## Alternatives
- Pre-fill with the tool under test: least work, but the test becomes circular and the 95% bars stop measuring anything.
- Keep fully manual entry: no bias from suggestions, but the user declined the effort.

## Consequences
The answer key can carry Claude's mistakes that the user accepted without noticing (anchoring). Claude and ReNikud are independent sources, so their errors are not expected to match, but a shared error would count as right. Step 1's measurement records that the key was suggested and reviewed, not written from scratch.
