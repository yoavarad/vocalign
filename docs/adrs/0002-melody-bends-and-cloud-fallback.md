# ADR 0002: Small melody bends allowed; cloud fallback allowed

## Status
Accepted, 2026-12-05.

## Context
Strict syllable equality is hard for a weak local model. A local 6 GB model may not write good enough Hebrew.

## Decision
- Allow small bends: split a held note, merge repeated same-pitch notes, add or drop a short pickup syllable. Bends are penalized and shown in the output.
- If the local model fails the user's singing test at the first decision point and fewer than 5% of candidates pass the hard rules, constrained writing is tried first. If it still fails, or if 5% or more passed, a cloud LLM translator may be used for personal use.

## Alternatives
- Strict syllable equality: simpler, but many lines hard to write.
- Local only: fallback would be a bigger model, more constraint work, or lower expectations.

## Consequences
The song model needs per-slot bend flags; scorer, constraints and metrics account for bends. The cloud path sends lyrics to an outside service and costs money per song.
