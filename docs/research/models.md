# Local model comparison

Step 0 research, 2026-12-08. **Status: speed and memory measured; the user's ratings and hand counts are pending, so there is no recommendation yet.**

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

- Dicta publishes **no GGUF of 3.0 1.7B Instruct** (**verified**). Its quantized Instruct repositories are FP8 and W4A16, which the card's usage section pairs with vLLM (**unverified** that they cannot run on Windows another way). So the plan is to convert the BF16 weights to an F16 GGUF here (about 3.45 GB more on disk, **unverified**).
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

PowerShell, from the main checkout's root (`data/` is git-ignored). `$src` is the folder holding `spikes/models`.

```powershell
$d = "$PWD\data\spikes\models"; $src = "$PWD\.ydk\worktrees\8\spikes\models"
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
| Share natural (user, 10 lines) | pending | pending |
| Share with correct syllable count (hand count, 10 lines) | pending | pending |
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

The blind sheet is `data/spikes/models/rate_sheet.md` (20 lines). The key is `rate_key.json` beside it; open it only after rating. Further figures that could identify a model are held back until then; they are in `data/spikes/models/results/`.
