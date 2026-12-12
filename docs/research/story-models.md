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

## Results

Measured 2026-12-12 on this machine (Intel Core Ultra 7 155H, 22 logical processors, Windows 11), CPU only (**verified**). The pre-registration above was committed in `a28dcc8`, before the first download, and is unchanged since (**verified**, `git log -p` of this file). Everything below this heading was written after measuring (**verified**, same history).

### Setup

- Spike scripts: [`spikes/story/fetch.py`](../../spikes/story/fetch.py) downloads the files at the pinned revisions and checks SHA-256; [`spikes/story/measure.py`](../../spikes/story/measure.py) scores the pairs and times the section. Both run with `python -I`. Files go to `data/spikes/models/story/` (git-ignored); only ONNX graphs, tokenizer, config and model-card files were downloaded, no code or pickle files (**verified**).
- Install: `uv venv --python 3.12 data/spikes/models/story-venv` then `uv pip install -r spikes/story/requirements.txt` (onnxruntime 1.32.0, tokenizers 0.23.3, numpy 2.5.5) installed cleanly on Windows in about 3 s from the uv cache, with no torch in the environment (**verified**, `uv pip list`). tokenizers pulls in huggingface-hub, which is never called (**verified**).
- Every session reported only `CPUExecutionProvider` (**verified**, asserted in `measure.py`).
- Scores are identical across two runs (**verified**); times vary by up to about 50 % between runs (**verified**).
- The first two timing runs were without the 7B (bar 3 above omits "beside the 7B" by mistake; [ydk:req:softscore/story-model-selection] rule 1 and [ydk:nfr:softscore/story-cpu-time] ask for it). After the user allowed reading the 7B files, the timing was repeated beside it: see [CPU time beside the 7B](#cpu-time-beside-the-7b) (**verified**).

### Candidates

Licenses: each repository declares its license only in the model card's metadata and has no LICENSE file (**verified**, API file listing and card read). The Apache License 2.0 text (apache.org/licenses/LICENSE-2.0.txt, SHA-256 `cfc7749b96f63bd31c3c42b5c471bf756814053e847c10f3eb003417bc523d30`) was read: section 2 grants a perpetual, worldwide, no-charge copyright license to reproduce and distribute the Work (**verified**). The MIT text that bge's card links (FlagEmbedding `LICENSE`, SHA-256 `587a673933425dbc36ec61268d3b954051b2d3ef3c9b322ede357976055ffdd5`) was read: it permits use "without restriction" with the notice kept (**verified**). Both allow personal and research use (**judgment** from those texts). bge's card also says "The released models can be used for commercial purposes free of charge" (**verified**). The NLI models were trained on SNLI and MultiNLI and the embedding models on many datasets with their own licenses; whether those bind the weights is **unverified** (**judgment**: not a blocker for personal and research use).

| Key | Repository | Revision | File | Size (bytes) | SHA-256 | License |
|---|---|---|---|---|---|---|
| nli-deberta-v3-xsmall | [cross-encoder/nli-deberta-v3-xsmall](https://huggingface.co/cross-encoder/nli-deberta-v3-xsmall) | `a150876415327c80daeff35ca6f68f5ed8cf5c24` | `onnx/model.onnx` (FP32) | 284,200,859 | `7105da41f625c42eca24e9465ec99150d02a80e644659d7a1daa93a6357155d4` | Apache 2.0 |
| nli-minilm2-l6-h768 | [cross-encoder/nli-MiniLM2-L6-H768](https://huggingface.co/cross-encoder/nli-MiniLM2-L6-H768) | `b95119ce93d3e065de6214e38cd4a97b0f2f2c6d` | `onnx/model.onnx` (FP32) | 328,649,957 | `807d33fffefd95ad60e2a91f54eed50a92aa53c077945a6842bb587a49a3fdf3` | Apache 2.0 |
| nli-deberta-v3-small-q | [cross-encoder/nli-deberta-v3-small](https://huggingface.co/cross-encoder/nli-deberta-v3-small) | `fa2804872c3b4bd748f38c0185cc85775361e735` | `onnx/model_quint8_avx2.onnx` (8-bit) | 172,503,005 | `03c2221313dc0c3eac9cec1f746d1319d33f2c2901fcce1c0f08f4daac9b6dae` | Apache 2.0 |
| all-minilm-l6-v2 | [sentence-transformers/all-MiniLM-L6-v2](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2) | `1110a243fdf4706b3f48f1d95db1a4f5529b4d41` | `onnx/model.onnx` (FP32) | 90,405,214 | `6fd5d72fe4589f189f8ebc006442dbb529bb7ce38f8082112682524616046452` | Apache 2.0 |
| bge-small-en-v1.5 | [BAAI/bge-small-en-v1.5](https://huggingface.co/BAAI/bge-small-en-v1.5) | `5c38ec7c405ec4b44b94cc5a9bb96e735b38267a` | `onnx/model.onnx` (FP32) | 133,093,490 | `828e1496d7fabb79cfa4dcd84fa38625c0d3d21da474a00f08db0f559940cf35` | MIT |

All sizes and SHA-256 are **verified**: computed on the downloaded files and matched to the repositories' LFS hashes. Each model also needs its `tokenizer.json` (DeBERTa 8.66 MB, MiniLM2 1.36 MB, all-MiniLM 0.47 MB, bge 0.71 MB) and `config.json`; the embedding models need `1_Pooling/config.json` (all-MiniLM: mean pooling; bge: CLS-token pooling, **verified**). Their hashes are printed by `fetch.py` (**verified**, run output).

- The manifest's proposed `nli-deberta-v3-small` in FP32 is 568,032,787 bytes, over the 500 MB limit (**verified**, API listing), so it was measured only as the published 8-bit AVX2 file. This CPU has AVX2 and no AVX-512 (**verified**, docs/research/models.md).
- All three NLI models output contradiction at index 0 (**verified**, `config.json` `id2label`).

### Pairs: contradiction (larger of both directions)

| Pair | deberta-v3-xsmall | MiniLM2-L6-H768 | deberta-v3-small 8-bit |
|---|---|---|---|
| R1 | 0.9996 | 0.9987 | 0.9998 |
| R2 | 0.9996 | 0.9988 | 0.9998 |
| R3 | 0.9987 | 0.9951 | 0.9980 |
| R4 | 0.9992 | 0.9985 | 0.9996 |
| R5 | 0.9994 | 0.9981 | 0.9996 |
| P1 | 0.0003 | 0.0014 | 0.0001 |
| P2 | 0.0003 | 0.0006 | 0.0001 |
| P3 | 0.0005 | 0.0018 | 0.0002 |
| P4 | 0.0004 | 0.0006 | 0.0001 |
| P5 | 0.0005 | 0.0029 | 0.0002 |
| U1 (info) | 0.9889 | 0.9770 | 0.9986 |
| U2 (info) | 0.0160 | 0.4871 | 0.8395 |
| U3 (info) | 0.9959 | 0.9955 | 0.9994 |
| Timing section | 0.0035 | 0.1084 | 0.0033 |
| At 0.5: reversals caught | 5 of 5 | 5 of 5 | 5 of 5 |
| At 0.5: paraphrases flagged | 0 of 5 | 0 of 5 | 0 of 5 |
| Gap (lowest R minus highest P) | 0.9982 | 0.9922 | 0.9978 |

All **verified**. Unrelated back-translations mostly read as contradictions too (U1, U3 for all three), so an unrelated back-translation would usually be marked reversed as well as lost (**verified** on these 3 pairs; **judgment**: harmless, since both carry the same floor penalty).

### Pairs: similarity (cosine)

| Pair | all-MiniLM-L6-v2 | bge-small-en-v1.5 |
|---|---|---|
| R1 | 0.9130 | 0.9070 |
| R2 | 0.8657 | 0.7669 |
| R3 | 0.9951 | 0.9959 |
| R4 | 0.7300 | 0.7471 |
| R5 | 0.8930 | 0.8925 |
| P1 | 0.8580 | 0.9464 |
| P2 | 0.9142 | 0.9575 |
| P3 | 0.9417 | 0.9825 |
| P4 | 0.8731 | 0.9454 |
| P5 | 0.7629 | 0.9330 |
| U1 (info) | 0.0822 | 0.4227 |
| U2 (info) | 0.0375 | 0.4655 |
| U3 (info) | 0.0630 | 0.2250 |
| Timing section | 0.8987 | 0.9427 |
| Floor by the pre-registered rule | 0.65 | 0.80 |
| Paraphrases below the floor | 0 of 5 | 0 of 5 |
| Unrelated below the floor | 3 of 3 | 3 of 3 |
| Gap (lowest P minus highest U) | 0.6807 | 0.4675 |

All **verified**. Reversals keep high similarity (0.73 to 0.996), which confirms that similarity alone misses negation (design part 3) and the NLI model is needed (**verified** on these pairs).

### CPU time

Timing section, mean of 10 runs after one warm-up, two runs of the script (**verified**; without the 7B, see Setup):

| Model | Run 1 mean (max) | Run 2 mean (max) |
|---|---|---|
| deberta-v3-xsmall, both directions | 0.616 s (0.678) | 0.630 s (0.717) |
| MiniLM2-L6-H768, both directions | 0.548 s (0.597) | 0.515 s (0.561) |
| deberta-v3-small 8-bit, both directions | 0.714 s (0.779) | 0.763 s (1.095) |
| all-MiniLM-L6-v2, two embeddings | 0.249 s (0.277) | 0.374 s (0.546) |
| bge-small-en-v1.5, two embeddings | 0.285 s (0.309) | 0.272 s (0.336) |

Per pair (first call, no warm-up, runs 1 and 2): NLI both directions 0.12 to 0.34 s, embeddings 0.05 to 0.41 s; a third run after a type-only script fix gave the same scores and up to 0.55 s per embedding pair (**verified**, `measure.py` output). Load time per model 1.4 to 2.6 s (**verified**).

## Choice (approved by the user 2026-12-13)

The user approved the proposal below on 2026-12-13 (**user report**, relayed by the coordinator; recorded on issue #97).

By the pre-registered rules; numbers are **verified** from the tables above, choices follow the pre-registered rules, and other **judgment** is marked:

- **NLI: cross-encoder/nli-deberta-v3-xsmall**, `onnx/model.onnx` at `a150876415327c80daeff35ca6f68f5ed8cf5c24`, 284 MB, Apache 2.0. Largest gap (0.9982); all three NLI candidates meet bar 1, and the margins differ only in the third decimal (**judgment**: the choice between them is not meaningful on 10 pairs; deberta-v3-small 8-bit would do as well).
- **Embedding: sentence-transformers/all-MiniLM-L6-v2**, `onnx/model.onnx` at `1110a243fdf4706b3f48f1d95db1a4f5529b4d41`, 90 MB, Apache 2.0, mean pooling. Larger gap (0.6807 against 0.4675).
- **story_contradiction_limit = 0.5** (unchanged placeholder; meets bar 1 with 5 of 5 and 0 of 5).
- **story_similarity_floor = 0.65** (0.7629 minus 0.10, rounded down to 0.05; meets bar 2 with 0 of 5).
- **CPU time**: 0.62 + 0.25 = about 0.87 s per 8-line section (run 1; run 2 about 1.00 s), under the 2 s limit without the 7B on the GPU (**verified**); beside the resident 7B about 0.79 s idle and 0.86 s while it generates (**verified**, below).
- Setup (**judgment**, proposal): `VOCALIGN_NLI_MODEL` and `VOCALIGN_EMBED_MODEL` point at the two `model.onnx` files; each file's `tokenizer.json` and `config.json` (and `1_Pooling/config.json` for the embedding) sit beside it in the same folder layout as the repository.

Significance (**judgment**): 10 pairs is a small sample, and every candidate separates them with a wide margin, so these numbers show the models are not obviously unfit and say little about which is better. Back-translated lyric lines are shorter and stranger than these sentences; the real check is the user's ratings at the decision point. A floor of 0.65 sits about 0.11 below the weakest paraphrase here (P5), so looser back-translations may be flagged lost more often than these pairs suggest (**unverified**).

Questions settled by the user's approval: the two models and the two limits, and the re-run beside the 7B (done below). Still open:

1. The preset JSON (`src/vocalign/scorer/presets/song-feel.json`) still holds the 0.5 floor placeholder; issue #101 (ONNX adapters, final story limits) sets it after approval, as #97 scopes the JSON out.
2. Whether the NLI model should be the 8-bit deberta-v3-small (172 MB, smaller file, slightly slower here) instead of the FP32 xsmall (284 MB).

## CPU time beside the 7B

Measured 2026-12-13, after the user approved reading the 7B files (`data/spikes/models/gguf/dictalm2.0-instruct.Q4_K_M.gguf` and `data/spikes/models/llama-b12387/`). [`spikes/story/hold_7b.py`](../../spikes/story/hold_7b.py) loads the 7B through the `vocalign.models` adapter (PR #118) in its own process and keeps it resident, all 33 of 33 layers on the GPU, 1317 MiB GPU memory left free, about 4.6 GB in use (**verified**, adapter log and `nvidia-smi`). `measure.py` then runs unchanged in the story venv. Two conditions: **idle** (7B loaded, not generating) and **busy** (7B generating 64-token completions of an invented prompt in a loop, 25 completions during the run) (**verified**). Scores were identical to the runs without the 7B (**verified**).

Timing section, mean of 10 runs after one warm-up (max in brackets), seconds (**verified**):

| Model | Idle | Busy |
|---|---|---|
| deberta-v3-xsmall, both directions | 0.594 (0.713) | 0.647 (0.712) |
| MiniLM2-L6-H768, both directions | 0.451 (0.483) | 0.505 (0.595) |
| deberta-v3-small 8-bit, both directions | 0.582 (0.633) | 0.668 (0.736) |
| all-MiniLM-L6-v2, two embeddings | 0.198 (0.256) | 0.209 (0.249) |
| bge-small-en-v1.5, two embeddings | 0.261 (0.360) | 0.253 (0.294) |

The chosen pair takes 0.594 + 0.198 = **0.79 s idle** and 0.647 + 0.209 = **0.86 s busy** per 8-line section, under the 2 s limit of [ydk:nfr:softscore/story-cpu-time] (**verified**). In the real pipeline the story check runs between generations, so the idle figure is the closer one (**judgment**).
