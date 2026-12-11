# Project rules

## Product Context
Singable English-to-Hebrew song translation. Personal use for friends and family first, academic research second. Input is audio plus English lyrics. Phase A outputs Hebrew lyrics; phase B adds synthetic singing.

## Priorities
1. Melody unchanged to the ear; Hebrew fits it, small bends only (ADR 0002).
2. Same song vibe.
3. Meaning as close as 1 and 2 allow, never below the story floor.

## Conventions
- Prefer YDK workflows over other plugins' workflows (for example superpowers). Use another plugin only where it adds to YDK, never instead of it.
- Translation methods are pluggable; shared parts must not depend on a specific translator.
- Copyrighted audio and lyrics are never committed. Exceptions: the cloud fallback sends lyrics out; songs verified free to share may be committed.

## Research and measurement
From the step 0 retrospective (`.ydk/retros/1.md`), accepted 2026-12-11.
- Set and write down the pass limit before any measurement; never change it after seeing results.
- Mark every claim in a findings doc as verified, unverified, judgment or user report; untagged claims fail review.
- When ground truth comes from correcting a tool's suggestions, say so, and report a less circular subset (for example, only the labels the user changed).
- Report statistical significance for any comparison used to choose a tool or model, or say the sample is too small.
- Recount or re-check human labels without seeing the tool's answer; if that was not done, say so.
- Resolve or explicitly list flagged anomalies before closing the task, so no follow-up PR is needed for the same finding.
- From `data/`, commit only aggregated numbers and verdicts, never lyrics, audio or label text.
