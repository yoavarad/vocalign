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
- Copyrighted audio and lyrics are never committed; they stay under `data/` (git-ignored). Exception: songs verified free to share may be committed.
- AI coding agents may read, print and edit files under `data/`, lyrics included (user decision, 2026-12-13). What an agent reads is sent to its model provider. The product itself still runs offline (`ydk:nfr:system/offline`).

## Research and measurement
From the step 0 retrospective (`.ydk/retros/1.md`), accepted 2026-12-11.
- Set and write down the pass limit before any measurement; never change it after seeing results.
- Mark every claim in a findings doc as verified, unverified, judgment or user report; untagged claims fail review.
- When ground truth comes from correcting a tool's suggestions, say so, and report a less circular subset (for example, only the labels the user changed).
- Report statistical significance for any comparison used to choose a tool or model, or say the sample is too small.
- Recount or re-check human labels without seeing the tool's answer; if that was not done, say so.
- Resolve or explicitly list flagged anomalies before closing the task, so no follow-up PR is needed for the same finding.
- From `data/`, commit only aggregated numbers and verdicts, never lyrics, audio or label text.

## Step 1 conventions
From the step 1 Stage 01 spec (`docs/specs/step1-overview.md`), 2026-12-11.
- Call the Hebrew sound tool once per whole line, never on a single word and never with a newline; recompute the whole line after any edit.
- The sound tool runs on the CPU only, so it can share the machine with a model on the GPU.
- A word the tool cannot read is reported as could-not-read, never guessed as pass or fail; the fix is a pronunciation override.
- Hand-edited JSON files reject unknown fields and list every problem with its location, not only the first.
- Errors from commands: a code and a message on stderr, exit 2 for invalid input, 3 for a missing sound tool, 1 for internal errors.
- Score reports and phonology test sets for real material go under `data/`; committed fixtures use invented lines with generic words only.
- Product code is managed with uv (`uv sync`, `uv run`, `uv.lock` committed) and linted and formatted with ruff (ADR 0008). Step 0 spikes keep their own venvs.
- CI: the `AUTOMERGE_TOKEN` repo secret (fine-grained PAT, contents read/write on this repo) is optional; with it, the sync-activity push makes PR CI rerun.

## Step 2 conventions
From the step 2 Stage 01 spec (`docs/specs/step2-overview.md`, ADR 0011), 2026-12-11.
- Translators only write Hebrew; scoring, ranking, repair and picking live in the shared pipeline. Shared modules never import a translator.
- One language model is resident on the GPU per run; the sound tool and the story models run on the CPU.
- Model-based scores only penalise and flag; they never decide pass or fail and never reject a section.
- Filling a reserved soft-score place changes its value only, never the report layout; the score command stays rules-only.
- The pass share is counted one fixed way (`ydk:req:translator/pass-share-log`); never change the counting after seeing results.
- Run logs and ratings files hold Hebrew and back-translations: they stay under `data/`; findings docs copy numbers only.
- Commands never overwrite a non-empty output folder, so a filled ratings file cannot be lost.
- Story models stay "(proposed)" until the research task has read their licenses and measured them.

## Step 2 retro rules
From the step 2 retrospective (`.ydk/retros/88.md`), accepted 2026-12-19.
- Run the real models end to end once, on a small input, as soon as the first command path exists.
- A merge requires every check on the exact head commit to have succeeded; the absence of a failure is not enough.
- Tests never create large real files; patch pinned sizes down.
- Before the next translation method is judged, check meaning per line, not only per section.
- Report a metric as not measured when its inputs were not collected, even if the tool prints a number.
