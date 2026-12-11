# Step 2 glossary

Locked terms for the step 2 spec. Song terms (candidate, flagged line, story, back-translation, rating, decision point, practice song, preset) are defined in [CONTEXT.md](../../CONTEXT.md), and step 1 terms (draft, score report, rank key, soft penalty, warning) in [step1-glossary.md](step1-glossary.md); neither is repeated here. This list adds the terms step 2 introduces and names the synonyms not to use.

| Term | Meaning | DO NOT USE |
|---|---|---|
| **Translator** | A pluggable method that writes Hebrew for a section and nothing else [ydk:contract:translator/Translator] | generator, writer (for the method), backend |
| **Local translator 5a** | The step 2 translator, registered as local-5a: the resident model writes drafts and the shared scorer filters them | baseline model, 5a model |
| **Request** | What a translator receives for one section [ydk:entity:translator/SectionRequest] | prompt (the prompt is 5a's own text), job, task |
| **Whole-section draft** | One model output holding a Hebrew line for every non-locked line of a section; a draft in the step 1 sense | sample, generation, completion |
| **Unusable output** | A model output dropped without becoming a candidate, counted by reason [ydk:req:translator/draft-output] | invalid draft, garbage, error |
| **Resident model** | The one language model loaded on the GPU for a whole run [ydk:contract:models/LocalModel] | the LLM, the 7B (in prose), generator |
| **Pipeline** | The shared, translator-independent run per section [ydk:contract:translator/SectionPipeline] | orchestrator, engine, driver |
| **Pass share** | Passing draft lines over all draft lines, counted as in [ydk:req:translator/pass-share-log] | pass rate (in specs), yield, hit rate |
| **Repair round** | The one extra round of single-line rewrites for a line with no passing candidate [ydk:req:translator/repair-round] | retry, fix-up, second pass |
| **Rescued line** | A line whose repair round produced a passing candidate | fixed line, recovered line |
| **Least-bad candidate** | The candidate with the lowest rank key when none passes; delivered flagged | best failing, fallback line |
| **Soft scorer** | The component giving story and naturalness [ydk:contract:softscore/SoftScorer] | judge, critic, evaluator |
| **Naturalness** | Mean per-token log-probability of a Hebrew line under the resident model, as a penalty [ydk:req:softscore/naturalness] | fluency, perplexity (in prose) |
| **Story check** | The per-section back-translation, contradiction and similarity result [ydk:entity:softscore/StoryCheck] | meaning score, semantic check |
| **Suspect story** | A story check marked reversed, lost or both | failed story, rejected section |
| **Self-grading** | The resident model scoring text it wrote itself; a recorded known limit | self-evaluation bias (in prose) |
| **Picker** | The component that keeps the top candidates and chooses one per line by rhyme group [ydk:contract:picker/Picker] | selector, assembler (the assembler is step 3) |
| **Option** | A candidate that takes part in picking for its line [ydk:req:picker/top-candidates] | choice, alternative |
| **Run log** | The record of one translate run [ydk:entity:translator/RunLog] | trace, history, report (reserved for the score report) |
| **Ratings file** | The hand-edited file of a rater's judgements [ydk:entity:ratings/Ratings] | feedback file, review file |
| **Ratings template** | A ratings file freshly written by the translate command, nothing rated yet | blank, form |
| **Singable without edits** | A line not marked hard to sing and sung exactly as delivered | good line, passing line (reserved for hard rules) |
| **Rater** | The person filling a ratings file, named by nickname only | user (in the file), reviewer, judge |

Line outcomes in a run log: **not needed**, **rescued**, **not rescued**. Story suspect kinds: **none**, **reversed**, **lost**, **reversed and lost**. Bad-line reasons: **hard to sing**, **unnatural**, **story lost**, **rhyme**, **other**. Unusable-output reasons: **wrong line count**, **Latin letters**, **empty line**, **cut off**.
