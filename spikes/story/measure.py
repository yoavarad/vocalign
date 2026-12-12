"""Throwaway spike: score the pre-registered pairs and time the 8-line section (docs/research/story-models.md).

Never imported by product code. onnxruntime CPU, tokenizers and numpy only; no torch. Reads only the files fetch.py
downloaded. Run with the venv under data/spikes/models/story-venv:
    python -I measure.py
"""
import json
import statistics
import time
from pathlib import Path

import numpy as np
import onnxruntime as ort
from tokenizers import Tokenizer

HERE = Path(__file__).resolve().parent
DATA = next(p / "data" for p in HERE.parents if (p / "data").is_dir()) / "spikes" / "models" / "story"

NLI = {"nli-deberta-v3-xsmall": "onnx/model.onnx", "nli-minilm2-l6-h768": "onnx/model.onnx",
       "nli-deberta-v3-small-q": "onnx/model_quint8_avx2.onnx"}
EMBED = {"all-minilm-l6-v2": "onnx/model.onnx", "bge-small-en-v1.5": "onnx/model.onnx"}

# Pre-registered in docs/research/story-models.md; copied verbatim.
PAIRS = {
    "R1": ("She opened the window and let the cold air in.", "She closed the window and kept the cold air out."),
    "R2": ("He always remembers to lock the front door.", "He never remembers to lock the front door."),
    "R3": ("The children arrived early and the train was late.", "The children arrived late and the train was early."),
    "R4": ("I will stay here with you tonight.", "I will leave you alone tonight."),
    "R5": ("The old dog won the race.", "The old dog lost the race."),
    "P1": ("We walked home slowly after dinner.", "After dinner we took our time walking home."),
    "P2": ("The shop on the corner sells fresh bread every morning.",
           "Every morning the corner shop has freshly baked bread for sale."),
    "P3": ("My brother fixed the broken chair yesterday.", "Yesterday the broken chair was repaired by my brother."),
    "P4": ("It started to rain, so we stayed inside.", "We remained indoors because the rain began."),
    "P5": ("Tell me you will wait for me.", "Say that you'll be waiting for me."),
    "U1": ("We walked home slowly after dinner.", "The old dog lost the race."),
    "U2": ("My brother fixed the broken chair yesterday.", "Say that you'll be waiting for me."),
    "U3": ("The shop on the corner sells fresh bread every morning.", "I will leave you alone tonight."),
}
SECTION_EN = " ".join([
    "The morning bus is running late again", "I count the puddles on the empty street",
    "A paper bag is dancing in the rain", "My coffee's cold, my shoes are full of sleet",
    "But you are waiting at the other end", "With two umbrellas and an easy smile",
    "So let the sky do anything it wants", "I'll walk the rest of it, mile after mile",
])
SECTION_BT = " ".join([
    "The bus in the morning is late once more", "I am counting puddles on a street with no one",
    "A paper bag dances in the rain", "The coffee is cold and my shoes are full of snow",
    "But you wait for me at the other side", "With two umbrellas and a light smile",
    "So the sky can do whatever it likes", "I will walk the rest, mile after mile",
])


def session(path: Path) -> ort.InferenceSession:
    s = ort.InferenceSession(str(path), providers=["CPUExecutionProvider"])
    assert s.get_providers() == ["CPUExecutionProvider"], s.get_providers()
    return s


def feeds(s: ort.InferenceSession, enc) -> dict:
    have = {"input_ids": enc.ids, "attention_mask": enc.attention_mask, "token_type_ids": enc.type_ids}
    return {i.name: np.array([have[i.name]], dtype=np.int64) for i in s.get_inputs()}


class Nli:
    def __init__(self, key: str):
        d = DATA / key
        self.tok = Tokenizer.from_file(str(d / "tokenizer.json"))
        self.tok.enable_truncation(512)
        self.s = session(d / NLI[key])
        labels = json.loads((d / "config.json").read_text(encoding="utf-8"))["id2label"]
        self.ci = int(next(k for k, v in labels.items() if v.lower() == "contradiction"))

    def contradiction(self, premise: str, hypothesis: str) -> float:
        out = self.s.run(None, feeds(self.s, self.tok.encode(premise, hypothesis)))
        logits = np.asarray(out[0])[0].astype(np.float64)
        p = np.exp(logits - logits.max())
        return float(p[self.ci] / p.sum())

    def both(self, a: str, b: str) -> float:
        return max(self.contradiction(a, b), self.contradiction(b, a))


class Embed:
    def __init__(self, key: str):
        d = DATA / key
        self.tok = Tokenizer.from_file(str(d / "tokenizer.json"))
        self.tok.enable_truncation(512)
        self.s = session(d / EMBED[key])
        self.cls = json.loads((d / "1_Pooling/config.json").read_text(encoding="utf-8"))["pooling_mode_cls_token"]

    def vec(self, text: str) -> np.ndarray:
        enc = self.tok.encode(text)
        h = np.asarray(self.s.run(None, feeds(self.s, enc))[0])[0].astype(np.float64)
        if self.cls:
            v = h[0]
        else:
            m = np.array(enc.attention_mask, dtype=np.float64)[:, None]
            v = (h * m).sum(0) / max(m.sum(), 1e-9)
        return v / np.linalg.norm(v)

    def similarity(self, a: str, b: str) -> float:
        return float(self.vec(a) @ self.vec(b))


def timed(fn, runs: int = 10) -> tuple[float, float]:
    fn()  # warm-up
    ts = []
    for _ in range(runs):
        t = time.perf_counter()
        fn()
        ts.append(time.perf_counter() - t)
    return statistics.mean(ts), max(ts)


def main() -> None:
    print("onnxruntime", ort.__version__, ort.get_available_providers())
    for key in NLI:
        t = time.perf_counter()
        m = Nli(key)
        load = time.perf_counter() - t
        print(f"\n== NLI {key} (load {load:.2f} s)")
        for pid, (a, b) in PAIRS.items():
            t = time.perf_counter()
            fwd, back = m.contradiction(a, b), m.contradiction(b, a)
            dt = time.perf_counter() - t
            print(f"  {pid}\tcontradiction {max(fwd, back):.4f}\t(fwd {fwd:.4f}, back {back:.4f})\t{dt:.3f} s")
        mean, worst = timed(lambda: m.both(SECTION_EN, SECTION_BT))
        print(f"  section both directions: mean {mean:.3f} s, max {worst:.3f} s, value {m.both(SECTION_EN, SECTION_BT):.4f}")
    for key in EMBED:
        t = time.perf_counter()
        e = Embed(key)
        load = time.perf_counter() - t
        print(f"\n== EMBED {key} (load {load:.2f} s, cls={e.cls})")
        for pid, (a, b) in PAIRS.items():
            t = time.perf_counter()
            sim = e.similarity(a, b)
            dt = time.perf_counter() - t
            print(f"  {pid}\tsimilarity {sim:.4f}\t{dt:.3f} s")
        mean, worst = timed(lambda: e.similarity(SECTION_EN, SECTION_BT))
        sim = e.similarity(SECTION_EN, SECTION_BT)
        print(f"  section two embeddings: mean {mean:.3f} s, max {worst:.3f} s, value {sim:.4f}")


if __name__ == "__main__":
    main()
