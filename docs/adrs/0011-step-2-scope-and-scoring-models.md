# ADR 0011: Step 2 scope, one resident model, and the soft-score and picking rules

## Status
Accepted for the spec, 2026-12-11 (user decisions in the step 2 Stage 01 session). Numbers marked (proposed) are the assistant's and can be overruled.

## Context
Build step 2 of the design adds the translator interface, the local translator 5a, basic rhyme-aware picking and the ratings file, tested on one practice verse, and ends at the decision point. Step 1's scorer reserved places for the model-based soft scores (ADR 0005). The machine has a 6 GB GPU; step 0 chose DictaLM 2.0 7B 4-bit, which uses about 4.4 GB and decodes about 29 tokens per second (docs/research/models.md). The design requires that a lost or reversed story be penalised and flagged, never rejected, and suggests back-translation with contradiction detection plus similarity.

## Decision
Step 2 builds: the translator interface; the local translator 5a; the story floor and naturalness soft scores only; one repair round; basic rhyme-aware picking; the ratings file; the translate command; and the practice-verse run with the pass share logged. Out of scope, with their step: mood (later, research track); voice and register checks, part-of-speech pairing for rich rhymes, kept text on its own slots, 5b and the full assembler (step 3); audio (step 4); the lyrics sheet and karaoke file (step 5).

1. **One resident model.** DictaLM 2.0 7B Q4_K_M on llama-cpp-python, loaded once per run, writes the candidates, back-translates for the story check, and scores naturalness. Self-grading bias is a recorded known limit, checked against the user's ratings at the decision point.
2. **Naturalness** is the mean per-token log-probability of the Hebrew line under that model: one forward pass, deterministic. A 1-5 rating by the model is a later option.
3. **Story floor.** The model back-translates the section's Hebrew to English; on the CPU, an English NLI model gives the contradiction probability and a sentence-embedding model the similarity. Both models are (proposed) and are chosen by a research task (license, size, CPU speed, Windows install) before any measurement. A lost or reversed story is penalised heavily and flagged, never rejected, and shown with its back-translation.
4. **Effort.** 40 whole-section drafts per section by default, set by a flag; the share of candidates passing the hard rules is logged, counted one fixed way.
5. **Repair.** One round for lines with no passing candidate: the best failing candidates and the scorer's reasons go back to the translator, which rewrites that line only, up to 10 attempts; then the least-bad candidate is delivered flagged. How often repair rescues a line is logged.
6. **Picking.** Keep the top 5 candidates per line by rank key. For each rhyme group, try every combination of its lines' options and take the best total: rhyme grade first, then rank. When a line has a passing option, only passing options take part (proposed). Step 3's assembler reuses the picker.
7. **Preset.** "song feel" gets a story weight (4), a story floor penalty (20), a contradiction limit (0.5) and a similarity floor (0.5) as placeholders until the research task, and a naturalness weight (0.5), all (proposed), to be tuned against ratings.

Supporting choices (proposed): the translator only writes, and a shared pipeline scores, ranks, repairs and picks, so a second translator cannot score its own way; the scorer takes an optional soft scorer, and filling story and naturalness changes only those two values in the report; the score command stays rules-only; exit code 4 for an unavailable model; the translate command never writes into a non-empty folder.

## Alternatives
1. **Two models** (a second model, or Dicta-LM 3.0 1.7B, as an independent judge): removes self-grading, but both do not fit beside the 7B in 6 GB, and loading them in turn costs time per draft. Rejected for step 2; revisited if the ratings show the bias.
2. **Naturalness as a 1-5 rating by the model**: closer to a human judgement, but sampled, slower (a generation per line) and coarse. Deferred. **Perplexity under a separate Hebrew model**: needs a second model on the GPU. Rejected.
3. **Story by embedding similarity alone**: cheaper, but misses negation, which the design names. **Hebrew-side NLI or a cross-lingual model without back-translation**: no back-translation to show the user, and the design asks for one; no verified Hebrew NLI model is known. **Story judged by the 7B itself as a yes/no question**: more self-grading. **Rejecting suspect sections**: the design forbids it because detection is unreliable.
4. **Fewer drafts (10-20)** finish faster but, at step 0's 6% exact-count hit rate, leave many lines with no passing candidate. **More (100+)** exceed the 10-minute verse budget. **Line-by-line generation** loses story and rhyme context across lines.
5. **No repair** delivers more flagged lines and wastes the scorer's reasons. **Several rounds** or **asking the user** add time and work before the decision point measures what 5a alone can do.
6. **Greedy picking** (best candidate per line) ignores rhyme. **A full search across the whole section** (all lines at once) grows too fast and is step 3's assembler. **Rhyme grade over hard rules** could pick a broken line for a better rhyme; hence the passing-only rule.
7. **Leaving the soft scores unweighted** until ratings exist would rank only by rules and rhyme, so story could not protect the floor. **Tuning weights now** has no ratings to tune against.

## Consequences
- Step 2 adds a translator dependency group (llama-cpp-python, CUDA packages, llama.cpp libraries) and two CPU story models; everything stays local and lyrics never leave the machine.
- The first step 2 task is research: choose and verify the story models and set their limits before measuring.
- The score report layout is unchanged; step 1's expected report stays byte-identical.
- Naturalness and story are rough hints until compared with ratings; the decision-point record states the comparison and its sample size.
- The pass share decides, with the singing test, whether step 3 builds 5b or the cloud translator may be used (ADR 0002).
