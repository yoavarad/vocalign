# vocalign step 1: song model, Hebrew phonology, scorer (overview)

Status: draft for review, 2026-12-11. Stage 01 Rewrite of build step 1 of the approved design in [2026-12-05-song-translation-design.md](2026-12-05-song-translation-design.md) (parts 1, 2 and 3). Items marked **(proposed)** were filled in by the assistant and can be overruled. Terms follow [CONTEXT.md](../../CONTEXT.md) and [step1-glossary.md](step1-glossary.md).

Detail lives in three narratives:

- [song-model.md](song-model.md): the shared song file.
- [hebrew-phonology.md](hebrew-phonology.md): Hebrew text to syllables, stress and rhyme sound, and the 50-line accuracy test.
- [scorer.md](scorer.md): hard rules, rhyme grade, bend penalty and the score report.

## Problem

The user (WHO) wants to sing English songs in Hebrew with friends and family on the original melody. Every later part of vocalign, from the local translator in step 2 to the lyrics sheet in step 5, has to answer one question about a Hebrew line: does it fit this melody? Today nothing answers it (WHAT). Without a shared song file, a reliable syllable and stress reading of unvowelled Hebrew, and one checker that every translator shares, step 2 cannot filter candidates, the decision point cannot be reached, and a second translator would need its own checker, which the design names as a failure (WHY). Step 1 succeeds when a hand-written song file and hand-written Hebrew lines go in, and a report comes out that says, per line, whether it fits and why not, with the Hebrew reading trusted at the accuracy bars below (SUCCESS).

## Success criteria

Step 1 is done when all of these hold:

1. The sound tool passes all three bars on the 50-line hand-checked test, or, by the user's decision of 2026-12-11 (ADR 0006), the fallback in [ydk:req:phonology/tool-fallback] has run to its end and the kept tool and its miss rate per measure are recorded in docs/research/phonology.md. The bars: syllables at least 95% [ydk:nfr:phonology/syllable-accuracy], stress at least 95% [ydk:nfr:phonology/stress-accuracy], optional-syllable sets at least 95% [ydk:nfr:phonology/optional-accuracy], on a set meeting [ydk:nfr:phonology/test-set-size].
2. Every acceptance criterion listed in the step 1 requirement manifests is covered by a passing unit test; the test manifests are [ydk:test:song/loader.unit], [ydk:test:phonology/analysis.unit], [ydk:test:phonology/accuracy.unit], [ydk:test:scorer/hard-rules.unit] and [ydk:test:scorer/rhyme.unit].
3. The end-to-end test [ydk:test:cli/score.e2e] passes: one command turns an invented two-section fixture song and draft into a report identical to the committed expected report.
4. The integration test [ydk:test:phonology/renikud.integration] passes on the project laptop with the real tool on the CPU.
5. Timing: phonology mean at most 0.15 s per line and P95 at most 0.3 s [ydk:nfr:phonology/cpu-latency]; scoring P95 at most 100 ms per line of up to 20 slots and 16 form combinations, and at most 2 s in the worst case of 256 combinations [ydk:nfr:scorer/line-latency].
6. No network use at run time [ydk:nfr:system/offline].
7. The verification plugins enabled in .ydk/config.yaml pass: lint-ruff, types-ty, tests-pytest, python-quality, cli-error-handling and cli-output-format.

## Scope

**IN (step 1)**

- Song model file format, loading and validation (design part 1).
- Hebrew phonology on one sound tool behind a replaceable seam, with optional-syllable and prefix rules and pronunciation overrides (part 2).
- The 50-line accuracy test command and running it; the Phonikud fallback only if the first tool fails a bar.
- Rules-only scorer (part 3, ADR 0005): the three hard rules, rhyme grade, dropped rhyme, bend penalty, the "song feel" preset, and report places for voice, register, story, naturalness and mood marked not scored.
- Two commands: score and phonology-test.

**OUT (not built in step 1, and not to be built as a side effect)**

- Any translator, candidate generation or translator interface (parts 4 and 5).
- Picking one candidate per line, retry of failing lines, delivering flagged lines, matching identical sections (part 6).
- Audio analysis or any automatic writing of song models (part 7); song models are written by hand.
- Lyrics sheet, karaoke file, vowelled Hebrew output, backing track (part 8).
- Ratings file (part 9).
- English rhyme-group detection; rhyme groups are typed by hand.
- Any network service, GUI, model download at run time, or GPU use.
- A command to print a line's syllables for writing overrides.

**DEFERRED (with the step that owns it)**

- Model-based soft scores (story and back-translation, naturalness, mood) and voice and register checks: step 2, with their preset weights. **Step 2 amendment** (ADR 0011): step 2 builds story and naturalness only; voice and register move to step 3, mood to a later step.
- Part-of-speech pairing for rich rhymes: step 3 (**Step 2 amendment**; was step 2), needs a tagger.
- Checking that kept text lands on its own slots: step 3 (**Step 2 amendment**; was step 2).
- Shared rhyme preferences across repeated sections: step 3, with the assembler.
- A separate Stage 01 pass for each later part before it is built.

## Stack (proposed, ADR 0008)

Python 3.12 on Windows 11, one installable package with a pyproject file, managed with uv. Pydantic 2 parses and validates the JSON files. The sound tool is [ydk:lib:phonology/renikud] on onnxruntime for the CPU. Tests use pytest; lint and formatting use ruff and types use ty, as already configured in the repository. The command line uses the standard library's argument parser. No other runtime dependencies.

## Architecture

Three modules and one command layer, each owning one job:

| Module | Owns | Depends on | Used by |
|---|---|---|---|
| song | reading and validating song models and drafts [ydk:contract:song/SongModelStore] | nothing in vocalign | phonology (overrides only), scorer, commands |
| phonology | Hebrew line analysis [ydk:contract:phonology/Phonology], the tool seam [ydk:contract:phonology/SoundTool], the accuracy test [ydk:contract:phonology/AccuracyTest] | song | scorer, commands |
| scorer | hard rules, rhyme, penalties, presets [ydk:contract:scorer/Scorer] | song, phonology contract | commands |
| commands | [ydk:cli:vocalign/score], [ydk:cli:vocalign/phonology-test] | all three | nobody |

Forbidden dependencies:

- song never imports phonology, scorer or commands.
- Only the tool adapters inside phonology import the sound-tool packages or onnxruntime.
- scorer never imports a tool adapter; it receives a phonology object.
- Nothing imports the command layer.
- No module knows about translators (ADR 0001): the scorer takes Hebrew text and a song model, nothing else.

## Flow: hand-written song to score report

1. The user writes a song model for one section by hand under data/ (see [song-model.md](song-model.md)): lines with their English, rhyme group labels, slots with strength, phrase starts and bend permissions, and any pronunciation overrides. They write a draft with Hebrew text per line id.
2. The user runs [ydk:cli:vocalign/score] with the song file, the draft and optionally a preset name and an output path.
3. The song module loads and validates the song [ydk:req:song/model-validity] and the draft. Any problem stops the run with [ydk:exception:song/SongModelInvalid], [ydk:exception:scorer/DraftInvalid] or [ydk:exception:cli/InputFileUnreadable], listing every problem.
4. The scorer loads the preset; an unknown name stops the run with [ydk:exception:scorer/PresetInvalid].
5. For each draft line and each locked line, phonology analyses the Hebrew line once through the sound tool and applies overrides and rules (see [hebrew-phonology.md](hebrew-phonology.md)). A missing tool stops the run with [ydk:exception:phonology/PhonologyUnavailable].
6. The scorer searches for the best alignment of syllables to slots and judges the three hard rules, then grades each rhyme group (see [scorer.md](scorer.md)).
7. The report [ydk:entity:scorer/ScoreReport] goes to the output path, overwriting any file there, or to standard output; one summary line goes to standard error. Exit code 0 means the report was written, whatever the lines scored.
8. The user reads failing lines, edits the Hebrew or adds an override, and runs the command again.

## Flow: choosing the sound tool

1. The assistant drafts 50 new lyric-style lines with generic words; the user approves them and writes every word's allowed forms before seeing any tool output [ydk:req:phonology/hand-check-protocol].
2. The user runs [ydk:cli:vocalign/phonology-test] on the default tool. The command checks that the set has 50 lines, at least 250 words, at least 30 words with an optional syllable, and the category counts of the protocol (10 everyday, 5 slang, 5 names or loanwords, 10 vocal shva, 5 hataf, 5 furtive patah), then analyses every line without overrides and writes [ydk:entity:phonology/AccuracyReport].
3. If any bar fails, the Phonikud adapter [ydk:lib:phonology/phonikud] is built and the test repeated; the decision follows [ydk:req:phonology/tool-fallback] and is logged in docs/research/phonology.md with counts only.

## Cross-cutting rules

All commands follow [ydk:crosscut:cli/conventions]: UTF-8 files, results on standard output or the output file, errors on standard error as a code and a message with one line per problem, exit codes 0 success, 1 internal error, 2 invalid input, 3 sound tool unavailable, no network, byte-identical reports for identical inputs.

## Errors

| Situation | Outcome |
|---|---|
| Song file missing, unreadable or not UTF-8 | [ydk:exception:cli/InputFileUnreadable], exit 2 |
| Song file malformed or inconsistent | [ydk:exception:song/SongModelInvalid] with every problem and its location, exit 2 |
| Draft names an unknown or locked line, or holds non-Hebrew letters or a newline | [ydk:exception:scorer/DraftInvalid], exit 2 |
| Unknown preset | [ydk:exception:scorer/PresetInvalid] naming the shipped presets, exit 2 |
| Sound tool package or model missing, or crashing | [ydk:exception:phonology/PhonologyUnavailable] with the setup step, exit 3 |
| Test set too small or malformed | [ydk:exception:phonology/TestSetInvalid], exit 2 |
| Output path cannot be written (missing folder, permission denied) | [ydk:exception:cli/OutputFileUnwritable], exit 2; an existing file at the path is overwritten |
| Draft with no lines | not an error: only locked lines are scored; with no locked lines the report holds zero lines |
| A word the tool cannot read | not an error: the line is reported unreadable with a warning [ydk:req:phonology/unreadable-word] |
| A line breaking a hard rule | not an error: the line is reported failing, with the reason |

## Testing strategy

- **Unit tests** cover each module with hand-written inputs: small invented song files, drafts and phoneme strings. The phonology unit tests replace only the sound-tool seam with a stub that returns hand-written phoneme strings; scorer unit tests use a stub phonology that returns fixed word sounds. Everything inside vocalign runs for real: validation, syllable splitting, optional and prefix rules, override lookup, alignment search, rule checks, rhyme grading and preset loading are never mocked.
- **Integration test** [ydk:test:phonology/renikud.integration] runs the real tool on the CPU on invented generic lines, is opt-in, is skipped with a stated reason when the model is absent, and is not run in CI.
- **End-to-end test** [ydk:test:cli/score.e2e] runs the score command on an invented fixture song through the real loader, phonology rules and scorer, with the stub tool unless the opt-in real-tool run is selected, and compares the report byte for byte.
- **Accuracy run**: the 50-line test is a measurement, not a unit test. It runs by hand once per tool; its test set stays under data/.
- **Fixtures** contain no song lyrics: only invented lines with generic Hebrew and English words.

## Adversarial review

- **A word the tool does not know (slang, a name, a loanword)?** It comes back with a wrong reading or none. No vowel or no stress makes it unreadable: the line is reported as unreadable with a warning that suggests an override, never passed or failed by guess [ydk:req:phonology/unreadable-word]. A wrong but readable reading is fixed by a pronunciation override [ydk:entity:song/PronunciationOverride].
- **The same word needs different readings in two lines (a homograph, or a word read differently next to another)?** A line-scoped override beats a song-wide one [ydk:req:song/override-scope].
- **Two overrides for the same word conflict?** Same word and same scope is a song model problem that stops loading; different scopes follow the precedence rule.
- **An override never used?** A warning, not an error.
- **Zero lines pass?** Scoring still succeeds and reports each failure with its reason and a rank key [ydk:req:scorer/failure-order], so step 2 can deliver the least bad line. Nothing relaxes a rule.
- **Malformed song file, or a hand-edit typo?** Loading rejects unknown fields and lists every problem with its location in the file, not only the first [ydk:req:song/model-validity].
- **No GPU, or the GPU is busy with a model in step 2?** The sound tool runs on the CPU only and never asks for a GPU; the integration test checks this.
- **The sound tool crashes or its model file is missing?** The run stops with exit 3 and the setup step to run; the tool is deterministic, so there is no retry.
- **The tool's answer for a word changes with neighbouring words?** Phonology always analyses whole lines, never single words, and recomputes the whole line after any edit [ydk:req:phonology/line-call].
- **Too many optional-syllable combinations in one line?** The search stops at the preset's limit and the report warns [ydk:req:scorer/syllable-count].
- **A line too long for its slots?** The report gives the signed syllable difference to the nearest count the bends allow.
- **Malicious input?** Inputs are local files the user writes; the program only reads them, validates them and writes the report where told. Hebrew text with letters from other scripts is refused.
- **Song text leaking?** No network use [ydk:nfr:system/offline]; song files, drafts, reports and the test set stay under data/ and are never committed.
- **Concurrent runs or many lines?** Each run is a single process reading its own files; there is no shared state. Speed limits are set in the timing requirements above.

## Delivery increments (proposed)

1. Song module and its tests: load and validate a fixture song.
2. Phonology on the stub tool: splitting, rules, overrides, rhyme sound.
3. The real tool adapter and its integration test; then the 50-line test run and the tool decision.
4. Scorer: alignment and hard rules, then rhyme and the preset.
5. The score command and the end-to-end test.
