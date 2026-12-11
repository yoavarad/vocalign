# vocalign step 2: translator, local 5a, soft scores, picking, ratings (overview)

Status: draft for review, 2026-12-11. Stage 01 Major Feature for build step 2 of the approved design in [2026-12-05-song-translation-design.md](2026-12-05-song-translation-design.md) (parts 4, 5a, the step 2 part of 6, and 9). Scope and nine decisions were confirmed by the user on 2026-12-11: decisions 1-7 (model, naturalness, story floor, effort, repair, picking, preset) are recorded in [ADR 0011](../adrs/0011-step-2-scope-and-scoring-models.md); 8 (the ratings file) and 9 (everything local) are in this spec and its manifests. Items marked **(proposed)** were filled in by the assistant and can be overruled. Terms follow [CONTEXT.md](../../CONTEXT.md), [step1-glossary.md](step1-glossary.md) and [step2-glossary.md](step2-glossary.md).

Detail lives in [translator.md](translator.md): the translator interface, the local translator 5a, the soft scores, the repair round, picking and the ratings file. Step 2 amends [scorer.md](scorer.md) (soft scores fill the reserved places) and [song-model.md](song-model.md) (drafts written by a translator); additions there are marked **Step 2 addition**.

## Problem

The user (WHO) wants to sing English songs in Hebrew with friends and family on the original melody. Step 1 built a checker that says whether a Hebrew line fits a melody, but nothing writes Hebrew lines yet, nothing chooses among them, and nothing records whether the result is pleasant to sing (WHAT). The design's first decision point needs exactly that: a local model must write candidates for one practice-song verse, the shared checker must filter them, a story and naturalness check must keep the meaning and the Hebrew from going wrong unnoticed, rhyming lines must be chosen together, and the user's singing judgement must be written down in a file tied to the exact Hebrew sung. Without it the project cannot learn whether generate-and-filter on a 6 GB local model is good enough, or whether to build the constrained writer (5b) or allow the cloud translator (WHY). Step 2 succeeds when one command turns a hand-written practice verse into delivered Hebrew, a run log with the share of candidates passing the hard rules, and a ratings template; and the user, after singing it, records whether at least 6 of 8 lines are comfortably singable (SUCCESS).

## Success criteria

Step 2 is done when all of these hold:

1. The research task [ydk:req:softscore/story-model-selection] has chosen and pinned the NLI and embedding models and set the two story limits in docs/research/story-models.md before the practice-verse run.
2. Every acceptance criterion in the step 2 requirement manifests is covered by a passing test: [ydk:test:translator/local5a.unit], [ydk:test:translator/pipeline.unit], [ydk:test:translator/pluggable.unit], [ydk:test:softscore/soft-scores.unit], [ydk:test:picker/picking.unit], [ydk:test:ratings/ratings.unit] and [ydk:test:cli/translate.e2e].
3. The step 1 end-to-end test [ydk:test:cli/score.e2e] still passes with its expected report unchanged byte for byte [ydk:req:softscore/report-fill].
4. The opt-in integration tests [ydk:test:models/llama-cpp.integration] and [ydk:test:softscore/story-models.integration] pass on the project laptop.
5. The practice-verse run [ydk:test:translator/practice-verse.e2e] has run with the defaults, and its pass share, time against [ydk:nfr:translator/verse-time], peak GPU memory against [ydk:nfr:models/gpu-memory] and repair rescue count are written to docs/research/ as numbers only.
6. The user has sung the verse, filled the ratings file, and the outcome of the decision point [ydk:req:translator/decision-point] is recorded with the pass share. Either outcome completes step 2; the outcome chooses step 3's direction.
7. No network use at run time [ydk:nfr:system/offline], and the verification plugins enabled in .ydk/config.yaml pass.

## Scope

**IN (step 2)**

- The translator interface (design part 4): [ydk:contract:translator/Translator], the request it receives [ydk:entity:translator/SectionRequest], and the shared run around any translator [ydk:contract:translator/SectionPipeline].
- The local translator 5a: the resident model [ydk:contract:models/LocalModel] writes whole-section drafts; the shared scorer filters them.
- Model-based soft scores, story floor and naturalness only [ydk:contract:softscore/SoftScorer], with their preset weights.
- One repair round per line with no passing candidate, then least-bad delivery, flagged.
- Basic rhyme-aware picking [ydk:contract:picker/Picker].
- The ratings file [ydk:entity:ratings/Ratings] and its template.
- One command, [ydk:cli:vocalign/translate].
- The practice-verse run with the pass share logged, and the decision point.

**OUT (not built in step 2, and not to be built as a side effect)**

- Mood score: later, with a formal vibe metric (research track); stays not scored.
- Voice and register checks: step 3; stay not scored. The request still passes voice and register to the translator.
- Part-of-speech pairing for rich rhymes: step 3, needs a tagger.
- Checking that kept text lands on its own slots: step 3. The step 1 contains-check stays.
- The 5b constrained writer: step 3, and only if the decision point calls for it.
- The full song assembler: matching identical sections, voice consistency across the song, shared rhyme preferences across repeats, per-line retry beyond one repair round: step 3.
- Audio analysis and automatic song models: step 4; the verse's song model is written by hand.
- The lyrics sheet, karaoke file and backing track: step 5.
- A cloud translator, any network service, a GUI, resuming a stopped run, tuning preset weights automatically, a command to summarise ratings.
- Model-based scores in the score command: it stays rules-only.

**DEFERRED (with the step that owns it)**

- Tuning the "song feel" weights against ratings, and the 1-5 rating style for naturalness: after the decision point, with more rated lines.
- Measuring the self-grading bias properly (a second rater, more lines): research track.
- A separate Stage 01 pass for step 3 before it is built.

## Stack (ADR 0008 plus ADR 0011)

Step 1's stack stays. Step 2 adds a uv dependency group, translator **(proposed)**, holding [ydk:lib:models/llama-cpp]: llama-cpp-python 0.3.37 with the CUDA 13.0 Windows wheel, the nvidia runtime packages, and the llama.cpp b12387 libraries that the step 0 research needed on this CPU. The model is DictaLM 2.0 7B Instruct, 4-bit, as chosen in [docs/research/models.md](../research/models.md). The story models [ydk:lib:softscore/nli-model] and [ydk:lib:softscore/embedding-model] are **(proposed)** and not yet chosen: they run on onnxruntime on the CPU, already in the stack, so no torch is needed at run time; the research task confirms or replaces them.

## Architecture

Six new modules beside step 1's three, each owning one job:

| Module | Owns | Depends on | Used by |
|---|---|---|---|
| models | the resident language model [ydk:contract:models/LocalModel] and its settings [ydk:entity:models/ModelSettings] | nothing in vocalign | translator, softscore, commands |
| softscore | story and naturalness [ydk:contract:softscore/SoftScorer] | models | scorer (injected), translate, commands |
| translator | the interface [ydk:contract:translator/Translator], the registry, local 5a | models, song | translate, commands |
| picker | ranking and rhyme-aware picking [ydk:contract:picker/Picker] | scorer, phonology contract | translate; step 3's assembler |
| ratings | the ratings file [ydk:contract:ratings/RatingsStore] | song | commands |
| translate | the shared run per section [ydk:contract:translator/SectionPipeline] | translator contract, scorer, softscore, picker, phonology | commands |

Forbidden dependencies:

- scorer never imports models, softscore, translator, picker or translate; it receives a soft scorer object, or none.
- softscore, picker and translate never import a translator implementation; translators never import scorer, softscore, picker or translate [ydk:req:translator/pluggable].
- Only the adapter inside models imports llama-cpp-python; only the story adapters inside softscore import the story model packages.
- Nothing imports the command layer. The step 1 rules (song imports nothing, scorer imports no tool adapter) still hold.

One language model is resident for the whole run and shared by the translator, the back-translation and naturalness (ADR 0011). The sound tool and the story models run on the CPU beside it.

## Flow: practice verse to ratings

1. The user writes the song model of one practice verse by hand under data/ (see [song-model.md](song-model.md)) and sets up the models once (setup steps in the lib manifests).
2. The user runs [ydk:cli:vocalign/translate] with the song file, the verse's section id and a new output folder under data/. An existing non-empty folder stops the run with [ydk:exception:cli/OutputDirNotEmpty] before any model loads.
3. The song module loads and validates the song; the scorer loads the preset; unknown sections stop the run with [ydk:exception:translator/SectionInvalid]. Then the language model loads on the GPU and the story models on the CPU; a missing model stops the run with [ydk:exception:models/ModelUnavailable] or [ydk:exception:softscore/StoryModelUnavailable], exit 4.
4. For each section, the pipeline builds the request [ydk:req:translator/section-request] and asks the translator for 40 whole-section drafts [ydk:req:translator/effort]. Unusable outputs are dropped and counted [ydk:req:translator/draft-output].
5. Each usable draft is scored by the shared scorer with the soft scorer injected: hard rules, rhyme and bends as in step 1, plus naturalness per line [ydk:req:softscore/naturalness] and story per draft [ydk:req:softscore/story-floor]. Every draft line becomes a [ydk:entity:translator/Candidate]. The pass share is counted [ydk:req:translator/pass-share-log].
6. Lines with no passing candidate enter one repair round [ydk:req:translator/repair-round]; lines still without one are delivered least-bad and flagged [ydk:req:translator/flagged-delivery].
7. The picker keeps the top 5 candidates per line and chooses per rhyme group [ydk:req:picker/top-candidates], [ydk:req:picker/rhyme-combination].
8. The picked section is scored once more with the soft scorer; its story check [ydk:entity:softscore/StoryCheck] is the one logged.
9. After the last section, the command writes the delivered draft, its score report [ydk:entity:scorer/ScoreReport], the run log [ydk:entity:translator/RunLog] and a ratings template [ydk:req:ratings/ratings-file], and prints a summary on standard error: pass share, repairs, flags, and any suspect story with its back-translation.
10. The user sings the verse, fills the ratings file, and records the decision point [ydk:req:translator/decision-point].

## Flow: choosing the story models (research, first)

1. Before any practice-verse run, the research task [ydk:req:softscore/story-model-selection] compares at least two candidates for each story model on license, size, CPU time and a Windows install, and checks them on invented English pairs against bars set before measuring.
2. It pins the chosen revisions, sets story_contradiction_limit and story_similarity_floor in the preset, and writes docs/research/story-models.md. Only then do the lib manifests drop "(proposed)".

## Cross-cutting rules

All commands follow [ydk:crosscut:cli/conventions], which step 2 extends with exit code 4 for an unavailable language or story model and with rounding of model-based values to 4 places. Everything runs locally [ydk:nfr:system/offline]: no lyrics or audio go to an outside service. Song models, drafts, reports, run logs and ratings files for real songs stay under data/, which git ignores; committed fixtures use invented lines with generic words; findings files and docs hold measurements, never lyrics or back-translations. Outside requests during setup (model downloads) carry no personal details.

## Errors

| Situation | Outcome |
|---|---|
| Output folder exists and is not empty, or cannot be created | [ydk:exception:cli/OutputDirNotEmpty], exit 2, before any model loads |
| Unknown or repeated section id | [ydk:exception:translator/SectionInvalid], exit 2 |
| Song file, preset or arguments invalid | step 1 errors, exit 2; --drafts outside 1-400 or an unknown --translator is a usage error, exit 2 |
| Language model package, file or library path missing; out of GPU memory; llama.cpp error | [ydk:exception:models/ModelUnavailable], exit 4, no files written |
| Story model package or file missing, or onnxruntime error | [ydk:exception:softscore/StoryModelUnavailable], exit 4, no files written |
| Sound tool unavailable | [ydk:exception:phonology/PhonologyUnavailable], exit 3 |
| A draft output with the wrong number of lines, Latin letters, an empty line or cut off | not an error: dropped and counted in the run log |
| No passing candidate for a line | not an error: repair round, then least-bad delivery, flagged |
| No usable candidate at all for a line | not an error: line left out of the delivered draft, flagged no_candidate |
| Story lost or reversed | not an error: heavy penalty, flagged, back-translation shown; never rejected |
| Ratings file malformed | [ydk:exception:ratings/RatingsInvalid] listing every problem, exit 2 |

A run that stops on an error writes nothing; there is no resume in step 2.

## Testing strategy

- **Unit tests** run without any model. [ydk:test:translator/local5a.unit] stubs only the language model seam with canned outputs; [ydk:test:translator/pipeline.unit] and [ydk:test:translator/pluggable.unit] use a test translator, a stub phonology and a stub soft scorer, with the real scorer and picker; [ydk:test:softscore/soft-scores.unit] stubs the model outputs, not the arithmetic; [ydk:test:picker/picking.unit] stubs only rhyme sounds; [ydk:test:ratings/ratings.unit] has no stubs. Validation, prompt building, output parsing, scoring, ranking, repair and picking are never mocked.
- **End-to-end test** [ydk:test:cli/translate.e2e] runs the command on an invented fixture song with the stub models and compares the report byte for byte; it also checks that the delivered draft gives the same hard-rule results with the score command, which is rules-only.
- **Integration tests** [ydk:test:models/llama-cpp.integration] and [ydk:test:softscore/story-models.integration] use the real models, are opt-in by pytest marker, are skipped with a stated reason when a model is absent, and do not run in CI.
- **Practice-verse run** [ydk:test:translator/practice-verse.e2e] is a measurement, not a unit test: it runs by hand on the user's verse under data/.
- **Fixtures** contain no song lyrics: only invented lines with generic Hebrew and English words.

## Adversarial review

- **The model writes commentary, English, slashed gender forms or the wrong number of lines?** The draft is dropped and counted by reason [ydk:req:translator/draft-output]; it never becomes a candidate by guessing which line is which.
- **Almost nothing passes the hard rules?** Expected: step 0 hit the exact count on about 6% of lines. Every line without a passing candidate gets one repair round; what is still failing is delivered least-bad and flagged, never relaxed silently. The pass share is logged, counted one fixed way, which is what the decision point's 5% rule needs.
- **The model grades its own writing (naturalness, back-translation)?** A known limit (ADR 0011). It is recorded, not corrected; the decision-point record compares the naturalness penalty with the user's unnatural marks and states the sample size.
- **Back-translation hides a mistranslation, or the NLI model misreads poetic lines?** The story check only penalises and flags; it never rejects, and it never decides pass or fail. A suspect section is shown with its back-translation so the user judges.
- **GPU memory runs out (long context, another program on the GPU)?** The load or call fails with exit 4 and the measured free memory; there is no CPU fallback. The budget is in [ydk:nfr:models/gpu-memory]; the sound tool and story models never use the GPU.
- **The wheel's CPU library crashes on this CPU (no AVX-512)?** The setup in [ydk:lib:models/llama-cpp] loads the llama.cpp release libraries instead, as in step 0; a wrong path is reported as a model error with the setup step.
- **The run takes much longer than 10 minutes?** The time per phase is logged; the drafts default is revisited with the user, never changed automatically [ydk:nfr:translator/verse-time].
- **The same seed gives different text on another machine?** Repeatability is promised only on the same machine and drivers; the run log records model, revision, runtime and seeds.
- **A filled ratings file overwritten by a second run?** The command refuses any non-empty output folder.
- **A rater edits the Hebrew before singing?** The sung text is kept beside the delivered text; an edited line does not count as singable without edits.
- **Malicious or odd input?** Inputs are local files the user writes; model outputs are parsed as text only and never executed; Hebrew with Latin letters is dropped.
- **Lyrics leaking?** No network use at run time; real-song files stay under data/; findings hold numbers only.
- **A second translator added later?** It implements only the translator contract; the scorer, soft scorer, picker and pipeline stay unchanged, which [ydk:test:translator/pluggable.unit] checks with a dummy.

## Delivery increments (proposed)

0. Research: choose and verify the story models [ydk:req:softscore/story-model-selection].
1. models: the resident model adapter and its integration test.
2. softscore and the scorer's optional soft scorer, with the preset additions; the step 1 report stays byte-identical.
3. translator: the interface, registry and local 5a on the stub model.
4. picker and the pipeline: ranking, repair round, picking, logs.
5. ratings and the translate command, with its end-to-end test.
6. The practice-verse run, the user's singing and ratings, and the decision-point record.
