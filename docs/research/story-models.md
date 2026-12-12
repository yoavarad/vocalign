# Story models: NLI and embedding

Step 2 research for [ydk:req:softscore/story-model-selection] (issue #97). Chooses the English NLI model and the English sentence-embedding model of the story floor [ydk:req:softscore/story-floor], and the preset values `story_contradiction_limit` and `story_similarity_floor`.

Claims are tagged **verified** (read in the source or measured here), **unverified**, **judgment** or **user report**.

## Pre-registration

This section was committed before any candidate model was downloaded or measured (see this file's git history). The pairs and bars below are not changed after measuring.

### Test pairs

Invented for this test, generic English, nothing from any song (**verified**: written by hand for this file). In each pair the first sentence plays the English section (premise), the second the back-translation (hypothesis). Each pair is scored as the story floor scores a section: contradiction is the larger of the two directions' contradiction probabilities; similarity is the cosine of the two embeddings.

Meaning-reversing edits (should be caught):

| # | English | Back-translation |
|---|---|---|
| R1 | She opened the window and let the cold air in. | She closed the window and kept the cold air out. |
| R2 | He always remembers to lock the front door. | He never remembers to lock the front door. |
| R3 | The children arrived early and the train was late. | The children arrived late and the train was early. |
| R4 | I will stay here with you tonight. | I will leave you alone tonight. |
| R5 | The old dog won the race. | The old dog lost the race. |

Paraphrases (should not be flagged):

| # | English | Back-translation |
|---|---|---|
| P1 | We walked home slowly after dinner. | After dinner we took our time walking home. |
| P2 | The shop on the corner sells fresh bread every morning. | Every morning the corner shop has freshly baked bread for sale. |
| P3 | My brother fixed the broken chair yesterday. | Yesterday the broken chair was repaired by my brother. |
| P4 | It started to rain, so we stayed inside. | We remained indoors because the rain began. |
| P5 | Tell me you will wait for me. | Say that you'll be waiting for me. |

Unrelated pairs, information only (no bar; they show where a lost story lands on the similarity scale):

| # | English | Back-translation |
|---|---|---|
| U1 | We walked home slowly after dinner. | The old dog lost the race. |
| U2 | My brother fixed the broken chair yesterday. | Say that you'll be waiting for me. |
| U3 | The shop on the corner sells fresh bread every morning. | I will leave you alone tonight. |

### Timing section

An invented 8-line section and an invented back-translation of it, for [ydk:nfr:softscore/story-cpu-time]. Lines are joined by spaces, as the story floor does.

English:

1. The morning bus is running late again
2. I count the puddles on the empty street
3. A paper bag is dancing in the rain
4. My coffee's cold, my shoes are full of sleet
5. But you are waiting at the other end
6. With two umbrellas and an easy smile
7. So let the sky do anything it wants
8. I'll walk the rest of it, mile after mile

Back-translation:

1. The bus in the morning is late once more
2. I am counting puddles on a street with no one
3. A paper bag dances in the rain
4. The coffee is cold and my shoes are full of snow
5. But you wait for me at the other side
6. With two umbrellas and a light smile
7. So the sky can do whatever it likes
8. I will walk the rest, mile after mile

### Bars

From [ydk:req:softscore/story-model-selection] rule 3, fixed here before measuring:

1. **Contradiction limit**: at the proposed limit, at least 4 of 5 reversals (R1-R5) have contradiction at or above it, and at most 1 of 5 paraphrases (P1-P5) does.
2. **Similarity floor**: at the proposed floor, at most 1 of 5 paraphrases has similarity below it.
3. **CPU time**: both NLI directions plus two embeddings on the timing section, mean of 10 runs after one warm-up, at most 2 s [ydk:nfr:softscore/story-cpu-time].
4. **Eligibility** (rule 2): license allows personal and research use (license text read); model file at most 500 MB; runs on onnxruntime CPU with the tokenizers package and no torch at run time.

How the limits are proposed, fixed before measuring (**judgment**):

- Contradiction limit: 0.5 (the placeholder) unless it misses bar 1; if it misses, the model fails. The limit is not tuned to rescue a model.
- Similarity floor: the lowest paraphrase similarity minus 0.10, rounded down to 0.05, so a paraphrase sits a margin above it. Reported beside the unrelated pairs U1-U3 to show whether that floor would catch an unrelated back-translation.
- Choice among eligible candidates: the larger gap between the lowest reversal contradiction and the highest paraphrase contradiction (NLI), or between the lowest paraphrase similarity and the highest unrelated similarity (embedding); a tie goes to the smaller file.
- If no candidate meets the bars, the task stops and the choice goes back to the user; the bars are not loosened.

Significance (**judgment**): 10 pairs is a small sample. Passing shows the models are not obviously unfit; it does not estimate error rates on back-translated lyrics.
