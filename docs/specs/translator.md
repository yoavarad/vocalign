# Translator, local 5a, soft scores, picking and ratings (design parts 4, 5a, 6 and 9)

Part of the step 2 spec; overview in [step2-overview.md](step2-overview.md). Decisions are in [ADR 0011](../adrs/0011-step-2-scope-and-scoring-models.md).

## The translator interface

A translator [ydk:contract:translator/Translator] only writes Hebrew. Design part 4 asks for an interface that takes a whole section and returns ranked candidates per line, each tagged with its draft, with one checker shared by all translators. Step 2 splits that in two so that no translator can score or rank in its own way:

- the translator writes whole-section drafts, and rewrites one line on request;
- the shared pipeline [ydk:contract:translator/SectionPipeline] does everything else: it builds the request, scores every draft with the step 1 scorer, ranks candidates per line, runs the repair round, picks, and logs.

So "ranked candidates per line, each tagged with its draft" holds for every translator, and a second translator, a dummy in the tests or a cloud translator later, plugs in by name without touching the scorer, the soft scorer or the picker [ydk:req:translator/pluggable]. The translator knows nothing about audio and nothing about who checks its output.

**The request** [ydk:entity:translator/SectionRequest] holds one section: every line as a [ydk:entity:translator/LineTarget] (English, slot count, the fewest and most syllables the bends allow, rhyme group, kept text, and the locked Hebrew for a locked line), the voice and register, the English of the neighbouring sections as context, the preset name, and, for a repair, a [ydk:entity:translator/RepairNote]. How a song model section becomes a request is [ydk:req:translator/section-request].

**Drafts** come back as a [ydk:entity:translator/DraftBatch]: usable drafts, each a step 1 draft [ydk:entity:scorer/Draft] holding every non-locked line of the section, plus a count of unusable outputs per reason.

## The local translator 5a

5a is generate-and-filter: the resident model writes many drafts, and the shared scorer filters them. It is the baseline that 5b must beat (design part 5).

**The resident model** [ydk:contract:models/LocalModel] is DictaLM 2.0 7B Instruct, 4-bit, on llama-cpp-python [ydk:lib:models/llama-cpp], loaded once on the GPU with the settings in [ydk:entity:models/ModelSettings]. The same loaded model writes the drafts, writes the repairs, back-translates for the story check and gives naturalness (ADR 0011 decision 1), so only one model is ever on the GPU.

**One draft is one model call** with sampling settings [ydk:entity:models/Sampling] from the step 0 spike **(proposed)**. The prompt is a Hebrew instruction **(proposed)** that numbers the section's English lines and gives, per line, its syllable target and rhyme group letter, the kept text it must contain, and the locked lines as fixed. It asks for one numbered Hebrew line per non-locked line and nothing else. Parsing and the reasons a draft is unusable are fixed in [ydk:req:translator/draft-output]: a draft with the wrong number of lines, Latin letters, an empty line, or cut off at the token limit gives no candidates. Writing whole sections, not single lines, lets the model keep the story and the rhymes across lines.

**Effort** [ydk:entity:translator/Effort] is 40 drafts per section by default, set by the command's drafts flag [ydk:req:translator/effort]. Each draft has its own seed, so a run repeats on the same machine.

## Scoring candidates

Every usable draft is scored by the shared scorer [ydk:contract:scorer/Scorer], with the soft scorer injected. Each draft line becomes a [ydk:entity:translator/Candidate] holding its step 1 line result [ydk:entity:scorer/LineScore], its draft index and its source.

**Pass share** [ydk:req:translator/pass-share-log]. A candidate passes when its status is pass, that is all three hard rules, with no soft score involved. The pass share is passing draft lines over all draft lines of non-locked lines, duplicates included, repairs excluded. Distinct-text counts and unusable drafts are logged beside it, so the share can be recomputed another way. This is the number the decision point's 5% rule reads, so it is counted one fixed way.

## Soft scores: story floor and naturalness

The soft scorer [ydk:contract:softscore/SoftScorer] adds the two model-based scores of step 2. Mood, voice and register stay not scored.

**Naturalness** [ydk:req:softscore/naturalness] is the mean per-token log-probability of the Hebrew line under the resident model, read in one forward pass with no sampling, so it repeats. Its penalty is the preset weight times the negative mean. A rating style of 1 to 5 from the model is a later option (ADR 0011 decision 2).

**Story floor** [ydk:req:softscore/story-floor] is judged per section, as the design's meaning rule asks:

1. the resident model back-translates the section's Hebrew to English, greedily;
2. on the CPU, the NLI model [ydk:lib:softscore/nli-model] gives the probability that the back-translation contradicts the English, both ways round, and the embedding model [ydk:lib:softscore/embedding-model] gives their similarity;
3. a contradiction at or above the preset limit marks the story reversed, a similarity below the preset floor marks it lost;
4. the penalty grows as similarity falls, and a suspect section adds the heavy story floor penalty.

The result is a [ydk:entity:softscore/StoryCheck]. A lost or reversed story is penalised heavily and flagged, never rejected: it never changes a line's pass or fail, and the suspect section is shown with its back-translation, because detection is unreliable (design part 3). Both story models and the two limits were chosen by the research task [ydk:req:softscore/story-model-selection] (docs/research/story-models.md: cross-encoder/nli-deberta-v3-xsmall and sentence-transformers/all-MiniLM-L6-v2), approved by the user on 2026-12-13.

**Known limit: self-grading.** The model that writes the Hebrew also back-translates it and grades its naturalness, so it may favour its own phrasing and read its own meaning back. Step 2 records this and checks it against the user's ratings at the decision point instead of adding a second model to the 6 GB GPU (ADR 0011 decision 1).

**How the scores fill the report** [ydk:req:softscore/report-fill]. Step 1 reserved the places [ydk:req:scorer/deferred-soft-scores]: every line result already has story, naturalness, mood, voice and register keys with the value not scored. With a soft scorer given, the scorer writes numbers into the story and naturalness places and nothing else changes: no field, key, warning kind or enum value is added, and the order stays. A line's story value is its section's penalty divided by the section's reported lines, so the report total counts it once. The soft penalty, the rank key and the report total include the new values like any scored value. Back-translations and story flags are not in the score report; they go to the run log. Without a soft scorer the output is exactly step 1's, which is why the score command, which stays rules-only, keeps its byte-identical expected report.

**Weights.** The "song feel" preset [ydk:entity:scorer/Preset] gets five additions, all **(proposed)** and to be tuned against ratings (ADR 0011 decision 7):

| Item | Value |
|---|---|
| Story weight, per unit of lost similarity | 4 |
| Story floor penalty, added to a suspect section | 20 |
| Contradiction limit (set by docs/research/story-models.md, approved) | 0.5 |
| Similarity floor (set by docs/research/story-models.md, approved) | 0.65 |
| Naturalness weight, per nat | 0.5 |

With these numbers a suspect section costs more than dropping three rhyme groups, so an intact story outranks rhyme. Naturalness at 0.5 per nat gives roughly 1 to 2.5 per line, about a bend's cost, so it competes with bends and rhyme rather than dominating them (unverified); the ratings at the decision point are the check, and the weight is tuned after them.

## Repair round

A line with no passing draft line gets one repair round [ydk:req:translator/repair-round] (ADR 0011 decision 5). The repair note shows the translator the line's 3 best failing candidates with the scorer's reasons as short sentences (the syllable difference, words crossing a phrase boundary, words with a strong stress clash, missing kept text) and asks for that line only. Each attempt is one model call; the round stops at the first passing attempt or after 10. Repair candidates are scored like draft lines; since they are not part of a whole-section draft, each takes the story share of the draft its best failing example came from, so its rank key compares with draft candidates **(proposed)**. The picked section's final story check covers them. There is no second round.

A line still without a passing candidate is delivered least-bad by the step 1 rank key, and flagged with its reasons [ydk:req:translator/flagged-delivery]. A line with no usable candidate at all is left out of the delivered draft and flagged no candidate. The run log records how often the repair round rescues a line.

## Picking

The picker [ydk:contract:picker/Picker] chooses one candidate per line so that rhyme groups agree (the step 2 part of design part 6; step 3's assembler reuses it).

1. **Keep the top 5** [ydk:req:picker/top-candidates]. A line's draft and repair candidates are ordered by the step 1 rank key, ties broken by draft index then repair attempt; exact text duplicates keep the best; the first 5 are kept. When any kept candidate passes, only passing ones take part **(proposed)**, so a rhyme can never buy a broken hard rule. When none passes, only the least-bad one takes part. A locked line takes part with its locked Hebrew only.
2. **Best total per rhyme group** [ydk:req:picker/rhyme-combination]. For each rhyme group, every combination of its lines' options is tried, at most 625 for a four-line group. Combinations compare by the group's rhyme grade first (its lowest pair, as in step 1), then by their summed rank keys, then by the earliest options. Lines outside rhyme groups take their first option.
3. **Final check.** Story is not rechecked per combination; the picked section is scored once more with the soft scorer, and that story check is the one logged and shown.

## Run outputs

The translate command [ydk:cli:vocalign/translate] writes four files into a new output folder, only after every section is done: the delivered draft, which the score command [ydk:cli:vocalign/score] can re-score; its score report [ydk:entity:scorer/ScoreReport] with story and naturalness filled; the run log [ydk:entity:translator/RunLog]; and the ratings template. The run log holds, per section, a [ydk:entity:translator/SectionLog] with draft counts, the pass share, one [ydk:entity:translator/LineOutcome] per line (candidates, passing, repair outcome, picked candidate, flags), the final story check with its back-translation, and the time per phase. It also records the model, its revision and runtime, the story models, the full preset, the effort and seeds, and the song file's hash instead of its lyrics, so a run can be reproduced. Run logs contain Hebrew and back-translations, so they stay under data/.

## Ratings file

The ratings file [ydk:entity:ratings/Ratings] follows design part 9 [ydk:req:ratings/ratings-file]. The translate command writes a template beside its outputs through [ydk:contract:ratings/RatingsStore]: for every translated section, a [ydk:entity:ratings/SectionRating] with singability and fun to be scored 1 to 5 and whether the rater would play it to friends, and for every line a [ydk:entity:ratings/LineRating] with the English, the delivered Hebrew, the Hebrew as sung (prefilled with the delivered text), the flag, and a bad mark with reasons (hard to sing, unnatural, story lost, rhyme, other). The rater is a nickname. The user edits the file by hand after singing; it stays under data/ratings/ and is never committed or sent anywhere. Loading rejects unknown fields and lists every problem with its location through [ydk:exception:ratings/RatingsInvalid].

A line counts as comfortably singable without edits when it is not marked hard to sing and was sung exactly as delivered, vowel marks and spacing aside. The decision point [ydk:req:translator/decision-point] passes when at least 6 of 8 lines (scaled for other lengths) count, and the rater would play the verse to friends.

## Tests

- [ydk:test:translator/local5a.unit]: prompts, parsing, unusable outputs and seeds on a stub model.
- [ydk:test:translator/pipeline.unit]: request building, pass share, repair, flagged delivery and the final story check, with the real scorer and picker.
- [ydk:test:translator/pluggable.unit]: a dummy translator and the import rule.
- [ydk:test:softscore/soft-scores.unit]: naturalness, story, the story share and the unchanged report layout.
- [ydk:test:picker/picking.unit]: ranking, passing-only options, rhyme-first combinations and determinism.
- [ydk:test:ratings/ratings.unit]: template, validation and the decision summary.
- [ydk:test:cli/translate.e2e], [ydk:test:models/llama-cpp.integration], [ydk:test:softscore/story-models.integration] and [ydk:test:translator/practice-verse.e2e]: see the overview's testing strategy.
