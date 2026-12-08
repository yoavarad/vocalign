"""Throwaway spike: compare Dicta-LM 3.0 1.7B and DictaLM 2.0 7B (4-bit) on this machine.

Never imported by product code. Setup and download commands: docs/research/models.md.
Run with the venv under data/spikes/models/venv:
    python -I compare.py run small     # Dicta-LM 3.0 1.7B Instruct
    python -I compare.py run large     # DictaLM 2.0 7B Instruct Q4_K_M
    python -I compare.py sheet         # blind rating sheet; never overwrites one
All inputs and outputs stay under data/spikes/models/. Nothing is sent anywhere.
"""
import atexit
import ctypes
import importlib
import json
import os
import random
import re
import subprocess
import sys
import sysconfig
import threading
import time
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
# data/ is git-ignored and lives in the main checkout, also when run from a worktree.
DATA = next(p / "data" for p in HERE.parents if (p / "data").is_dir()) / "spikes" / "models"
os.environ.setdefault("HF_HOME", str(DATA / "hf"))
os.environ["HF_HUB_OFFLINE"] = "1"  # this script never downloads

# Invented for this test; (line, English syllable count = target).
LINES = [
    ("I left the kettle humming in the dark", 10),
    ("Your yellow raincoat's still beside the door", 10),
    ("Come dance with me", 4),
    ("Nobody waters the lemon tree", 9),
    ("Tell me you will stay till morning", 8),
]
PER_LINE = 20
RATED_PER_LINE = 2  # 5 lines x 2 = 10 rated candidates per model
MAX_TOKENS = 64
SAMPLING = {"temp": 0.8, "top_p": 0.95, "top_k": 40, "min_p": 0.05, "repeat_penalty": 1.0}

PROMPT = (
    "תרגם את שורת השיר הבאה מאנגלית לעברית כך שאפשר יהיה לשיר אותה. "
    "השורה בעברית צריכה להיות בת {n} הברות בדיוק. "
    "כתוב רק את השורה בעברית, ללא הסברים.\n\n{line}"
)
# The system text is the default from the 3.0 model's chat_template.jinja.
SYSTEM_30 = (
    "You are a helpful AI assistant named Dicta-LM 3.0, Trained by Dicta, the Israel Center "
    "for Text Analysis. Your role is to provide accurate, helpful, and well-structured "
    "responses to user questions and requests.\nProvide clear, logical, and precise answers "
    "that thoroughly address what the user is asking for. Structure your responses in a way "
    "that is easy to understand and follow."
)
MODELS = {
    "small": {
        "id": "dicta-il/DictaLM-3.0-1.7B-Instruct (converted to F16 GGUF here)",
        "file": "DictaLM-3.0-1.7B-Instruct.F16.gguf",
        "template": "<|im_start|>system\n" + SYSTEM_30 + "<|im_end|>\n<|im_start|>user\n"
                    "{msg}<|im_end|>\n<|im_start|>assistant\n",
        "add_bos": False,
    },
    "large": {
        "id": "dicta-il/dictalm2.0-instruct-GGUF Q4_K_M",
        "file": "dictalm2.0-instruct.Q4_K_M.gguf",
        "template": "[INST] {msg} [/INST]\n",
        "add_bos": True,
    },
}


class GpuMemory:
    """Peak of nvidia-smi memory.used (whole GPU, MiB), sampled every 100 ms."""

    def __init__(self):
        self.proc = subprocess.Popen(
            ["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits", "-lms", "100"],
            stdout=subprocess.PIPE, text=True)
        atexit.register(self.proc.terminate)
        assert self.proc.stdout is not None
        self.last = self.peak = int(self.proc.stdout.readline())
        threading.Thread(target=self._read, daemon=True).start()

    def _read(self):
        assert self.proc.stdout is not None
        for line in self.proc.stdout:
            self.last = int(line)
            self.peak = max(self.peak, self.last)

    def reset(self):
        self.peak = self.last


# ReNikud reads context and does not take vowel marks (docs/research/phonology.md):
# it always gets the whole line written so far, never a lone word.
NIKUD = re.compile("[\u0591-\u05bd\u05bf\u05c1\u05c2\u05c4\u05c5\u05c7]")


def finished_part(text):
    """The line up to its last finished word (one followed by white space)."""
    words = text.split()
    return " ".join(words if text[-1:].isspace() else words[:-1])


def syllables(phonemize, text):
    """One syllable per vowel in ReNikud's phonemes, as in the phonology spike."""
    if not re.search("[א-ת]", text) or re.search("[A-Za-z0-9]", text):
        return None
    return sum(c in "aeiou" for c in phonemize(NIKUD.sub("", text)))


def generate(llm, prompt_tokens, seed, is_eog, on_line=None):
    """One candidate. on_line(line_so_far) runs between tokens, each time a word is
    finished (the result is provisional), and once on the whole finished line."""
    llm.reset()
    llm.set_seed(seed)
    out, text, sent, first, calls = [], "", "", None, []

    def check(so_far):
        nonlocal sent
        so_far = NIKUD.sub("", so_far)
        if on_line and so_far and so_far != sent:
            sent = so_far
            t = time.perf_counter()
            on_line(so_far)
            calls.append(time.perf_counter() - t)

    for token in llm.generate(prompt_tokens, **SAMPLING):
        first = first or time.perf_counter()
        if is_eog(token):
            break
        out.append(token)
        # "ignore" drops a Hebrew letter whose bytes are still split between tokens.
        text = llm.detokenize(out).decode("utf-8", "ignore").lstrip()
        if "\n" in text:
            break
        check(finished_part(text))
        if len(out) >= MAX_TOKENS:
            break
    line = text.split("\n")[0].strip()
    check(" ".join(line.split()))
    # Timed from the first token, so prompt processing is left out.
    assert first is not None
    return {"text": line, "tokens": len(out), "seconds": time.perf_counter() - first,
            "truncated": len(out) >= MAX_TOKENS, "calls": calls}


def one_pass(llm, spec, is_eog, on_line=None):
    rows = []
    for n, (line, target) in enumerate(LINES, 1):
        prompt = spec["template"].replace("{msg}", PROMPT.format(n=target, line=line))
        tokens = llm.tokenize(prompt.encode(), add_bos=spec["add_bos"], special=True)
        for i in range(PER_LINE):
            row = generate(llm, tokens, 1000 * n + i, is_eog, on_line)
            rows.append({"line": n, "target": target, "i": i, **row})
        print(f"  line {n} done")
    return rows


def speed(rows):
    # Tokens after the first one, over the time from the first one.
    return sum(max(r["tokens"] - 1, 0) for r in rows) / sum(r["seconds"] for r in rows)


def run(name):
    spec = MODELS[name]
    path = DATA / "gguf" / str(spec["file"])
    if not path.is_file():
        sys.exit(f"missing model file: {path} (see docs/research/models.md)")

    # CUDA runtime DLLs come from the nvidia-* wheels; llama.cpp finds them on PATH.
    cuda = Path(sysconfig.get_paths()["purelib"]) / "nvidia"
    for d in cuda.glob("*/bin/x86_64"):
        os.environ["PATH"] = str(d) + os.pathsep + os.environ["PATH"]
        os.add_dll_directory(str(d))
    # The wheel's own CPU library needs AVX-512, which this CPU lacks, so use llama.cpp's
    # release b12387 (the commit the wheel was built from), which picks a CPU backend at run time.
    libs = DATA / "llama-b12387"
    os.environ["LLAMA_CPP_LIB_PATH"] = str(libs)
    llama_cpp = importlib.import_module("llama_cpp")  # only in the spike venv
    from renikud_onnx import G2P

    ctypes.CDLL(str(libs / "ggml.dll"), winmode=0).ggml_backend_load_all_from_path(str(libs).encode())
    if not llama_cpp.llama_supports_gpu_offload():
        sys.exit("this llama-cpp-python build has no GPU support")
    renikud = G2P()
    memory = GpuMemory()
    idle = memory.last
    llm = llama_cpp.Llama(model_path=str(path), n_gpu_layers=-1, n_ctx=1024, verbose=True)
    llm.verbose = False  # keep the load log (check "offloaded N/N layers"), silence the rest

    def is_eog(token):
        return llama_cpp.llama_vocab_is_eog(llm._model.vocab, token)

    generate(llm, llm.tokenize(b"hello"), 0, is_eog)  # warm-up, not measured
    result: dict[str, Any] = {"model": spec["id"], "idle_mib": idle, "load_peak_mib": memory.peak,
              "sampling": SAMPLING, "llama_cpp": llama_cpp.__version__}
    for label, on_line in (("plain", None), ("callback", renikud.phonemize)):
        print(label)
        memory.reset()
        rows = one_pass(llm, spec, is_eog, on_line)
        calls = [c for r in rows for c in r.pop("calls")]
        result[label] = {"tokens_per_s": speed(rows), "peak_mib": memory.peak, "rows": rows}
        if calls:
            result[label].update(calls=len(calls), ms_per_call=1000 * sum(calls) / len(calls))
        print(f"  {speed(rows):.1f} tokens/s, peak {memory.peak} MiB (idle {idle})")
    memory.proc.terminate()

    plain = result["plain"]["rows"]
    result["same_text_both_passes"] = sum(
        a["text"] == b["text"] for a, b in zip(plain, result["callback"]["rows"]))
    for r in plain:
        r["syllables"] = syllables(renikud.phonemize, r["text"])
    result["share_target_count_renikud"] = sum(r["syllables"] == r["target"] for r in plain) / len(plain)
    out = DATA / "results" / f"{name}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"wrote {out}")


def sheet():
    target, key_file = DATA / "rate_sheet.md", DATA / "rate_key.json"
    if target.exists():
        sys.exit(f"{target} exists (may hold your marks), not overwritten")
    rng, picked = random.Random(), []
    for name in MODELS:
        result = json.loads((DATA / "results" / f"{name}.json").read_text(encoding="utf-8"))
        for n in range(1, len(LINES) + 1):
            rows = [r for r in result["plain"]["rows"] if r["line"] == n]
            # Random over all samples, so a model that repeats itself shows it.
            for r in rng.sample(rows, RATED_PER_LINE):
                picked.append({"model": name, **{k: r[k] for k in ("line", "i", "target", "syllables", "text")}})
    rng.shuffle(picked)
    table = [f"| {k} | {r['text'].replace('|', '/') or '(empty)'} |  |  |" for k, r in enumerate(picked, 1)]
    target.write_text(
        "# Rate these lines\n\n"
        "For each: **natural** = `y` if it reads as natural Hebrew, `n` if not. "
        "**syllables** = your own count. Do not open rate_key.json before you finish.\n\n"
        "| id | line | natural | syllables |\n|---|---|---|---|\n" + "\n".join(table) + "\n",
        encoding="utf-8")
    key_file.write_text(json.dumps(dict(enumerate(picked, 1)), ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"wrote {target} and {key_file}")


if __name__ == "__main__":
    if sys.argv[1:2] == ["run"] and sys.argv[2:3] and sys.argv[2] in MODELS:
        run(sys.argv[2])
    elif sys.argv[1:] == ["sheet"]:
        sheet()
    else:
        sys.exit(__doc__)
