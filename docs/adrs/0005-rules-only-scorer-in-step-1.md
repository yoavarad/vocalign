# ADR 0005: Rules-only scorer in step 1

## Status
Accepted, 2026-12-11 (user decision in the step 1 Stage 01 session).

## Context
The design's scorer (part 3) reports hard rules and soft scores: rhyme grade, story, naturalness, mood, register and voice consistency, and bend penalties. Story, naturalness and mood need language models (back-translation, contradiction detection), and voice and register cannot be read reliably from unvowelled Hebrew by rules. Step 1 has no translator yet, so model-based scores would have nothing to rank.

## Decision
The step 1 scorer is rules-only: the three hard rules (syllable count after allowed bends, including optional syllables; no word across a phrase boundary; per-word stress clash, fail on a strong slot, penalty on a normal one), rhyme grade by sound (rich, plain, weak), dropped rhymes, and bend penalties. Voice, register, story, naturalness and mood appear in every line result as not scored, so step 2 fills them without changing the report layout. Soft-score weights live in a named preset; step 1 ships "song feel".

## Alternatives
- Build all soft scores now: more work before step 2 needs them, and model choice for back-translation is still open.
- Leave the deferred scores out of the report: step 2 would change the report layout that tests and later parts rely on.

## Consequences
Step 2 adds the model-based scores and their preset weights. Rich rhymes that pair different parts of speech are recognised only from step 2, when a tagger is available. The scorer stays independent of any translator (ADR 0001).
