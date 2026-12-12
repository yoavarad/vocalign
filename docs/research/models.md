# Local model comparison

Step 0 research, 2026-12-08. **Status: measured and rated. The user accepted DictaLM 2.0 7B `Q4_K_M` as the local model on 2026-12-08. The evidence for choosing it is weak (see [Recommendation](#recommendation)).**

Claims are marked **verified** (read in the source or measured here) or **unverified**.

## Models

**Verified** from the publisher's Hugging Face account `dicta-il` (API file listing and model cards, 2026-12-08). Sizes are bytes of the files to download, in decimal GB. Licenses are the cards' tags; the license texts were not read.

| | Dicta-LM 3.0 1.7B | DictaLM 2.0 7B, 4-bit |
|---|---|---|
| Repository | [dicta-il/DictaLM-3.0-1.7B-Instruct](https://huggingface.co/dicta-il/DictaLM-3.0-1.7B-Instruct) | [dicta-il/dictalm2.0-instruct-GGUF](https://huggingface.co/dicta-il/dictalm2.0-instruct-GGUF) |
| Revision | `5add44d6941d6ffb9eb6cc6b516f9fb4fd472494` | `9ed3346a1440643825287abf86e28800005ec9b3` |
| File | `model.safetensors` (BF16) plus tokenizer files | `dictalm2.0-instruct.Q4_K_M.gguf` |
| Download | 3.46 GB | 4.37 GB |
| License | Apache 2.0 | Apache 2.0 |
| Gated | no | no |

- Dicta publishes **no GGUF of 3.0 1.7B Instruct** (**verified**). Its quantized Instruct repositories are FP8 and W4A16, which the card's usage section pairs with vLLM (**unverified** that they cannot run on Windows another way). So the BF16 weights were converted to an F16 GGUF here (3.45 GB more on disk, see [Installed](#installed)).
- Alternative without conversion: Dicta's own [DictaLM-3.0-1.7B-Thinking-GGUF](https://huggingface.co/dicta-il/DictaLM-3.0-1.7B-Thinking-GGUF) (Q4_K_M 1.11 GB, Q8_0 1.83 GB, BF16 3.45 GB; Apache 2.0, **verified**). It is a reasoning model that writes a thinking block before answering (**verified** from its card), a different model from Instruct. `compare.py` does not handle it as written.
- Third-party GGUFs of the Instruct model exist on Hugging Face (**verified** that the repositories are listed). Their contents were not checked.

## Runtime

**Chosen: llama-cpp-python 0.3.37, CUDA 13.0 Windows wheel** (MIT), one runtime for both models.

- The release has a Windows CUDA wheel; PyPI has source only; the newest release, 0.3.38, had no CUDA wheel on this date (**verified**).
- `Llama.generate` yields one token at a time and accepts a logits processor and a grammar, so code can act between tokens (**verified** by reading the wheel's `llama.py`). Run here with both models (**verified**).
- The wheel does not bundle the CUDA runtime DLLs (**verified** from its file list), so the `nvidia-*` packages supply them. With them it loads and runs on the GPU (**verified**).
- The wheel's own CPU library does not run here, so llama.cpp's release libraries are loaded instead (see [CPU library](#cpu-library)).
- This machine: RTX 4050 Laptop, 6141 MiB, driver 610.74, CUDA 13.3 reported by the driver (**verified**).
- Not chosen: PyTorch with Transformers and bitsandbytes, which would need the full 2.0 weights (14.5 GB, **verified**) to get 4-bit.

Package sizes (**verified** from release and PyPI file sizes and wheel file lists):

| Package | Download | Installed |
|---|---|---|
| llama-cpp-python 0.3.37 cu130 | 261 MB | 410 MB |
| nvidia-cublas 13.10.0.20 | 427 MB | 555 MB |
| nvidia-cuda-nvrtc 13.5.37 (required by cublas) | 49 MB | 119 MB |
| nvidia-cuda-runtime 13.5.37 | 3 MB | 10 MB |
| Total | 740 MB | 1.09 GB |

ReNikud, onnxruntime, numpy and the rest add roughly 50 MB of download and 120 MB installed (**unverified** estimate; the phonology venv, with both sound tools, holds 129 MB of packages, **verified**). The ReNikud model is 20.6 MB (**verified**, [phonology.md](phonology.md)).

For the conversion only: torch 2.15.0 CPU 127 MB and transformers 14 MB to download (**verified**), plus smaller packages; about 0.7 GB installed (**unverified**). Plus llama.cpp source at `a956a852c9c8bc1fb07206364838ddef299178c0`, the commit that llama-cpp-python 0.3.37 vendors (**verified**); the size of a shallow fetch is **unverified**.

## CPU library

**Verified**, 2026-12-08.

- With the wheel's own libraries, creating the llama.cpp context failed with Windows error `0xc000001d` (illegal instruction), with all layers on the GPU and with none. The faulting instruction was AVX-512 encoded, in the wheel's `ggml-cpu.dll`. The CPU (Intel Core Ultra 7 155H) has AVX2 but not AVX-512.
- Fix, approved by the user: llama.cpp's release [b12387](https://github.com/ggml-org/llama.cpp/releases/tag/b12387), `llama-b12387-bin-win-cuda-13.5-x64.zip` (202,791,657 bytes, SHA-256 `451b353723c8ef9788ed0b6757010500f01d89ffac6f9d7dc910997847f0361d`, checked before extracting; 246 MiB extracted into `data/spikes/models/llama-b12387/`). b12387 is the commit that llama-cpp-python 0.3.37 vendors.
- `compare.py` points `LLAMA_CPP_LIB_PATH` at that folder and calls `ggml_backend_load_all_from_path`. It then loads the CUDA backend and the `alderlake` CPU backend. No other download was needed.
- Step 1 will need the same workaround, or another build, on this machine (**unverified** which is best).

## Installed

**Verified**, measured 2026-12-08, under `data/spikes/models/`.

| Item | Size |
|---|---|
| Runtime venv | 1.2 GiB |
| Conversion venv (torch 2.15.0, transformers 5.27.0) | 942 MiB |
| llama.cpp source, shallow fetch | 226 MiB |
| 1.7B weights, `model.safetensors` | 3,441,185,576 bytes, SHA-256 matches the Hub's |
| 1.7B converted F16 GGUF | 3,447,348,576 bytes |
| 2.0 7B `Q4_K_M` GGUF | 4,374,991,808 bytes, SHA-256 matches the Hub's |

The conversion ran without errors and the converted model generates Hebrew. The 7B download stalled once and was restarted with `HF_HUB_DISABLE_XET=1` (plain HTTPS).

## Method

`spikes/models/compare.py` (throwaway). Choices below are the assistant's.

- 5 invented English lines, targets 10, 10, 4, 9 and 8 syllables; 20 samples per line per model; one fixed Hebrew instruction; temperature 0.8, top-p 0.95, top-k 40, min-p 0.05; at most 64 tokens; first output line kept.
- Two passes with the same seeds: plain, then with ReNikud run on the CPU. Whether the two passes give the same text is recorded.
- The callback gets the whole line written so far, never a lone word, with vowel marks removed and no newlines, each time a word is finished (followed by a space), and once on the finished line. Results on an unfinished line are provisional. This follows [phonology.md](phonology.md), "Calling the tool". No figures were measured the other way.
- Speed counts tokens after the first, so prompt processing is left out.
- Memory is the peak of `nvidia-smi` `memory.used` for the whole GPU, sampled every 100 ms; close other GPU programs. Windows may move GPU memory to system RAM without this number showing it (**unverified**), so a sharp slowdown near 6141 MiB is a warning.
- Automatic syllable count: one per vowel in ReNikud's phonemes. The plan's figure is the user's hand count on the rated lines.
- Blind sheet: 2 random samples per line per model (10 per model), shuffled, in `data/spikes/models/rate_sheet.md`; the key is in `rate_key.json`.

Tested without a language model (**verified**): the callback on a fake byte-split token stream with the real ReNikud (whole line so far, vowel marks removed), syllable count, sheet and key writing, refusal to overwrite the sheet, `nvidia-smi` sampling, and the missing-model message. Both models then ran end to end; all layers were on the GPU (29/29 for 1.7B, 33/33 for 7B).

- One ReNikud call on a four-word line took about 12 ms on this CPU (**verified**, 20 repeats, one run).

## Setup

This is the setup of the step 0 spike. To set up vocalign itself, see the [README](../../README.md#step-2-models-optional).

PowerShell, from the main checkout's root (`data/` is git-ignored). `$src` is the `spikes/models` folder.

```powershell
$d = "$PWD\data\spikes\models"; $src = "$PWD\spikes\models"
$env:PIP_CACHE_DIR = "$d\pip-cache"; $env:HF_HOME = "$d\hf"; $env:HF_HUB_DISABLE_TELEMETRY = "1"
python -m venv "$d\venv"
& "$d\venv\Scripts\python.exe" -m pip install -r "$src\requirements.txt"

$hf = "$d\venv\Scripts\hf.exe"
& $hf download renikud/renikud model.onnx
& $hf download dicta-il/dictalm2.0-instruct-GGUF dictalm2.0-instruct.Q4_K_M.gguf --revision 9ed3346a1440643825287abf86e28800005ec9b3 --local-dir "$d\gguf"
& $hf download dicta-il/DictaLM-3.0-1.7B-Instruct --revision 5add44d6941d6ffb9eb6cc6b516f9fb4fd472494 --local-dir "$d\hf-small"

# conversion, in its own venv
python -m venv "$d\venv-convert"
& "$d\venv-convert\Scripts\python.exe" -m pip install torch==2.15.0 transformers sentencepiece safetensors gguf
git init "$d\llama.cpp"
git -C "$d\llama.cpp" fetch --depth 1 https://github.com/ggml-org/llama.cpp a956a852c9c8bc1fb07206364838ddef299178c0
git -C "$d\llama.cpp" checkout FETCH_HEAD
& "$d\venv-convert\Scripts\python.exe" "$d\llama.cpp\convert_hf_to_gguf.py" "$d\hf-small" --outtype f16 --outfile "$d\gguf\DictaLM-3.0-1.7B-Instruct.F16.gguf"

# llama.cpp release libraries (see CPU library); check the SHA-256 before extracting
$zip = "$d\llama-bin-zip\llama.zip"; New-Item -ItemType Directory "$d\llama-bin-zip" | Out-Null
curl.exe -L -o $zip https://github.com/ggml-org/llama.cpp/releases/download/b12387/llama-b12387-bin-win-cuda-13.5-x64.zip
(Get-FileHash $zip -Algorithm SHA256).Hash
Expand-Archive $zip "$d\llama-b12387"

# run
$py = "$d\venv\Scripts\python.exe"
& $py -I "$src\compare.py" run small
& $py -I "$src\compare.py" run large
& $py -I "$src\compare.py" sheet
```

In each run's load log, check that all layers were offloaded to the GPU. The commands are as used, written in PowerShell; the session ran their equivalents in Git Bash (**unverified** as typed here).

## Results

**Verified** (measured here, 2026-12-08) unless marked. 100 lines per model per pass, about 1,200 tokens (mean 12 tokens per line).

| | Dicta-LM 3.0 1.7B (F16) | DictaLM 2.0 7B (Q4_K_M) |
|---|---|---|
| Peak GPU memory, plain / with callback | 3813 / 3813-3820 MiB | 4463 / 4463 MiB |
| Free of 6141 MiB at the peak | about 2.3 GiB | about 1.6 GiB |
| Tokens per second, plain (each run) | 38.7, 38.6, 38.6 | 29.0, 28.9 |
| Tokens per second, with callback (each run) | 25.1, 14.4, 22.6 | 22.6, 21.9 |
| Mean time per ReNikud call (each run) | 25, 66, 32 ms | 19, 21 ms |
| ReNikud calls per 100 lines | 586 | 505 |
| Share natural (user, 10 lines) | 3/10 (30%) | 6/10 (60%) |
| Share with correct syllable count (user's first hand count, 10 lines) | 0/10 (0%) | 0/10 (0%) |
| Share with correct syllable count (hand count after recount, 10 lines) | 1/10 (10%) | 0/10 (0%) |
| Share with correct count (ReNikud, same 10 lines) | 1/10 | 0/10 |
| Share with correct count (ReNikud, 100 lines) | 7% | 6% |

- Both models fit with the per-word check running. The check runs on the CPU and does not change GPU memory. Idle GPU memory was 0 MiB.
- Both passes gave the same text for all 100 lines, in the last run of each model.
- Neither model follows the syllable count from the instruction alone: on the 100 lines it averaged about 3 syllables over the target (ReNikud's count, whose accuracy on this output is **unverified**).
- Peak memory is with a 1024-token context. A longer context will use more (**unverified** how much).

Timing conditions:

- Other agents were using the machine. CPU load sampled just before and after runs ranged from 9% to 34%; it was not sampled during the first run of each model.
- Plain speed repeated closely. Speed with the callback did not for 1.7B: its slowest run (14.4) had 34% load before and 31% after. Treat the callback figure as load-dependent; about 22 to 25 tokens per second is what the lighter runs gave. The link to load is **unverified**.
- One ReNikud call took about 12 ms on an idle test and 19 to 66 ms beside generation. Contention with llama.cpp's CPU threads is a possible cause (**unverified**); thread counts were left at defaults and not tuned.
- AC power, "High performance" plan. `nvidia-smi` showed the GPU limited by its software power cap during a 7B run (1320 MHz, about 30 W), so other power settings may give other speeds (**unverified**).
- Speed counts decoding only. Prompt processing, repeated for every candidate, is left out.

## Rating

**Verified** (computed by script from `rate_sheet.md`, `rate_key.json` and the targets in `compare.py`, 2026-12-08) unless marked. The sheet, key and `diagnosis_private.md` are in `data/spikes/models/` (not committed). One rater (the user), blind, 10 lines per model.

- Rows 2, 5 and 11 (commentary or slashed gender forms) are marked unnatural with count `-`, by the user's rule. `-` counts as a missed syllable count. Two of the three are 1.7B's, one is 7B's. Without them, natural is 3/8 and 6/9.
- A syllable hit means the user's count equals the target for that English line. By the first counts neither model had one in its 10 lines; after the [recount](#recount) 1.7B has one (row 13) and 7B none.

### Duplicate rows

Both pairs are 7B's, and the user rated each pair the same way.

| Rows | Difference | Natural | User's count |
|---|---|---|---|
| 14 and 19 | identical | n, n | 16, 16 |
| 15 and 16 | final period only | y, y | 11, 11 |

Counting each pair once, natural is 3/10 for 1.7B and 5/8 for 7B (two-sided Fisher exact p = 0.34).

### User's count against ReNikud's

Same lines, 17 with a count from the user. The first counts agree on 10 (1.7B 5 of 8, 7B 5 of 9). Disagreements:

| Row | Model | Line | User, first count | ReNikud | Target | After recount |
|---|---|---|---|---|---|---|
| 1 | 7B | מעיל הגשם הצהוב שלך עוד נשאר ליד הדלת. | 23 | 18 | 10 | 18 |
| 4 | 7B | מעילך הצהוב עדיין ליד הדלת. | 13 | 14 | 10 | unresolved |
| 9 | 1.7B | שמלתך הצהובה עדיין לידו | 12 | 13 | 10 | unresolved |
| 13 | 1.7B | כולם שותלים את עץ הלימון | 11 | 9 | 9 | 9 (hit) |
| 14, 19 | 7B | השארתי את הקומקום מזמזם בחושך. | 16 | 13 | 10 | 13 |
| 17 | 1.7B | בוא נרקוד איתי. | 6 | 5 | 4 | 5 |

### Recount

On 2026-12-08 the user was shown rows 1, 13, 14 (with its duplicate 19) and 17, recounted them, and said ReNikud was right on all of those conflicts. Rows 4 and 9 also disagreed but were not shown to the user: they stay unresolved and keep the first count. The figures below are **verified** (recomputed by script, with ReNikud's count in place of the user's on rows 1, 13, 14, 17 and 19; `rate_sheet.md` was not edited).

| | First count | After recount |
|---|---|---|
| Agreement with ReNikud, all counted rows | 10/17 | 15/17 |
| Agreement, 1.7B | 5/8 | 7/8 |
| Agreement, 7B | 5/9 | 8/9 |
| Syllable hits, 1.7B | 0/10 | 1/10 |
| Syllable hits, 7B | 0/10 | 0/10 |

- The user's first hand counts were off on these lines (four distinct lines, five rows), so other first counts may be off too (**unverified**). Rows where the two counts agreed were not recounted.
- The recount was not blind to ReNikud's counts, so the agreement after it is not an independent measure.
- Only row 13 changes a hit. Rows 4 and 9 miss the target under either count. Hits of 1/10 against 0/10 give p = 1, and the change does not favour 7B.
- This is not a test of ReNikud's accuracy; that is step 1's test on hand-checked lines.

### Outputs that are not a plain line

Plain pass, 100 lines per model. Latin letters, slashes and cut-offs were recounted by script (**verified**); commentary was judged by reading (`diagnosis_private.md`).

| | 1.7B | 7B |
|---|---|---|
| Commentary or reasoning | 2 | 1 |
| Latin letters | 2 | 0 |
| Slashed gender forms | 2 | 1 |
| Cut off at 64 tokens | 1 | 0 |
| Distinct lines with any of these | 5 | 2 |

- 5 against 2 is not a significant difference (two-sided Fisher exact p = 0.44).
- Text after a first newline is discarded and the stop reason is not saved, so multi-line answers could not be counted.
- Removing the commentary lines barely moves speed (1.7B 38.6 to 38.2, 7B 28.9 to 28.8 tokens per second) and removing all lines in the table leaves ReNikud hits at 7 of 95 and 6 of 98 (**unverified**, from the diagnosis notes, not recomputed). About 12% of 1.7B's ReNikud calls came from its two reasoning outputs (**unverified**, estimate).
- 14 of 20 samples of 1.7B for "Tell me you will stay till morning" start with "תן לי" ("let me"), against 0 of 20 for 7B (**verified**). Both of 1.7B's commentary outputs are on that line.

## Recommendation

| Item | Value |
|---|---|
| Model id | `dicta-il/dictalm2.0-instruct-GGUF`, revision `9ed3346a1440643825287abf86e28800005ec9b3`, file `dictalm2.0-instruct.Q4_K_M.gguf` |
| Quantization | `Q4_K_M` (4-bit) |
| Runtime | llama-cpp-python 0.3.37 CUDA 13.0, with llama.cpp b12387 libraries (see [CPU library](#cpu-library)) |
| Tokens per second | 28.9 to 29.0 plain; 21.9 to 22.6 with the per-word check |
| Peak GPU memory | 4463 MiB of 6141 MiB, 1024-token context |

The figures are **verified**. The recommendation was the assistant's judgement; the user accepted it on 2026-12-08.

**The difference in naturalness is not statistically meaningful.** 6/10 against 3/10 gives a two-sided Fisher exact p = 0.37. Syllable hits by hand are 1/10 for 1.7B and 0/10 for 7B after the recount (first counts: 0/10 each; p = 1 either way), and ReNikud's hits on all 100 lines are 6 against 7 (p = 1). The test also treats the lines as independent, which they are not: 2 come from each of 5 English lines, and 7B repeated itself. One rater. Meaning, rhyme and singability were not rated.

Why 7B anyway:

- It leads on the only quality measure that differs, naturalness, though possibly by chance.
- It had fewer outputs that were not a plain line, and did not show the "Tell me" error (the first possibly by chance).
- It fits with the check running, with about 1.6 GiB free, and needs no conversion.

What it costs: 29 against 39 tokens per second plain (about the same with the check in the lighter runs), about 650 MiB more GPU memory, and 0.9 GB more to download.

What would reopen the choice:

- A larger blind rating that shows no gap, or favours 1.7B. Telling 60% from 30% reliably needs roughly 40 independent lines per model (**unverified**, normal approximation, 5% two-sided, 80% power).
- 1.7B under other settings: its `generation_config.json` recommends temperature 0.6 and top-k 20 (**verified**), the spike used 0.8 and 40, and the effect is untested. Neither model's prompt was tuned.
- Memory: a longer context, or another model loaded beside it, not fitting in 6 GB. The design allows loading models one at a time.
- Speed mattering more than expected, for example if generating many candidates per line makes runs too long.
- The step 2 verse: share of candidates passing the hard rules, and the user's singing test, are better evidence than this spike.

The CPU library workaround is part of the recommendation: on this CPU (no AVX-512) the wheel's own `ggml-cpu.dll` crashes with `0xc000001d` for either model, so llama.cpp's b12387 libraries must be loaded through `LLAMA_CPP_LIB_PATH` (**verified**, see [CPU library](#cpu-library)).

## Bearing on the design

Quoted from the [design](../specs/2026-12-05-song-translation-design.md), step 2 of the build order. No decision is changed here.

> **Decision point:** the user sings the verse over the original or unaccompanied. Pass: for an 8-line verse, at least 6 lines are comfortably singable without edits (scale proportionally for other lengths) and the user would want to play it to friends. If it fails and fewer than 5% of candidates pass the hard rules, build 5b and sing again before blaming the model. If it fails again, or fails with 5% or more passing, approach 1 may be used for personal use; 5b then continues as research only and is no longer part of phase A.

- Told the count but not constrained, the models hit it exactly on 7% (1.7B) and 6% (7B) of 100 lines by ReNikud (**verified**), and by hand on 1 of 10 (1.7B) and 0 of 10 (7B) after the recount (0 of 10 each by the first counts). On average they are about 3 syllables over. By line, 7B's hits are all on one of the 5 English lines.
- These are **not** the pass rate in the rule. The hard rules also cover phrase boundaries and stress, which can only remove candidates, while allowed bends and optional syllables widen the accepted counts. The net rate is unknown (**unverified**).
- The exact-count rate is close to the 5% line, so the step 2 rate may fall on either side, and which side decides between building 5b and allowing the cloud fallback. The step 2 log should be large enough to tell, and should say how candidates were counted.
- For 5a against 5b: with so few hits from the prompt alone, 5a needs many candidates per line (roughly 15 per exact-count hit on these lines, before stress), and some lines had none in 20. This is the gap 5b is meant to close; whether it does is untested.
