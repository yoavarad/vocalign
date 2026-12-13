# Documents

Terms are defined in [CONTEXT.md](../CONTEXT.md). Setup and usage are in the [project README](../README.md).

## Guides

- [setup-renikud.md](setup-renikud.md): installing the ReNikud sound tool.
- [project-rules.md](project-rules.md): product context, priorities and conventions.

## Specs

- [Song translation design](specs/2026-12-05-song-translation-design.md): the approved overall design and build steps.
- [Syllable label suggester](specs/2026-12-08-syllable-label-suggester-design.md): suggests where each sung syllable starts in audio.
- [Step 1 overview](specs/step1-overview.md): song model, Hebrew phonology and scorer.
- [Step 1 glossary](specs/step1-glossary.md): terms added in step 1.
- [Song model](specs/song-model.md): the song and draft file formats.
- [Hebrew phonology](specs/hebrew-phonology.md): sounds, syllables, stress and optional forms.
- [Scorer](specs/scorer.md): hard rules, rhyme, penalties and the report.
- [Step 2 overview](specs/step2-overview.md): translator, soft scores, picking and ratings.
- [Step 2 glossary](specs/step2-glossary.md): terms added in step 2.
- [Translator](specs/translator.md): local translator 5a, soft scores, repair, picking and ratings.

## Decision records (ADRs)

- [0001](adrs/0001-local-constrained-translator-first.md): local constrained translator first, behind a pluggable interface.
- [0002](adrs/0002-melody-bends-and-cloud-fallback.md): small melody bends and a cloud fallback allowed.
- [0003](adrs/0003-lines-phrases-and-slot-strength.md): lines and phrases are separate; three slot strengths.
- [0004](adrs/0004-suggested-syllable-labels.md): syllable labels suggested by alignment, fixed by hand.
- [0005](adrs/0005-rules-only-scorer-in-step-1.md): rules-only scorer in step 1.
- [0006](adrs/0006-renikud-sound-tool-with-fallback.md): ReNikud as the sound tool, with fallbacks.
- [0007](adrs/0007-phonology-pass-bars.md): 95% bars for syllables, stress and optional-syllable sets.
- [0008](adrs/0008-step-1-stack.md): step 1 stack.
- [0009](adrs/0009-hand-check-forms-suggested-by-claude.md): hand-check forms suggested by Claude, reviewed by the user.
- [0010](adrs/0010-optional-form-rules-v2.md): optional-form rules v2.
- [0011](adrs/0011-step-2-scope-and-scoring-models.md): step 2 scope, one resident model, soft-score and picking rules.

## Research

- [related-work.md](research/related-work.md): earlier work on singable translation.
- [papers.md](research/papers.md): paper notes on singable translation and Hebrew phonology.
- [phonology.md](research/phonology.md): sound tool choice and accuracy results.
- [models.md](research/models.md): local language model comparison and runtime.
- [story-models.md](research/story-models.md): choice of the NLI and embedding models.
- [audio.md](research/audio.md): audio alignment accuracy on one song.
- [karaoke.md](research/karaoke.md): karaoke file format and player choice.
- [practice-verse.md](research/practice-verse.md): the step 2 practice-verse run.
