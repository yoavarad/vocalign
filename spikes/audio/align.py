"""Suggest syllable start labels for a song folder: python align.py <song folder>

Throwaway spike. Reads song.wav and lyrics.txt, writes suggested.txt.
"""

import argparse
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
from ctc import forced_align, label_rows, stitch, write_labels
from syllables import Syllable, syllables, words

MODEL = "facebook/wav2vec2-lv-60-espeak-cv-ft"


def read_syllables(lyrics: Path) -> list[Syllable]:
    import cmudict

    model = None

    def guess(word: str) -> list[str]:
        nonlocal model
        if model is None:
            from g2p_en import G2p

            model = G2p()
        return model.predict(word.lower())

    return syllables(lyrics.read_text(encoding="utf-8-sig"), cmudict.dict(), guess)


def separate(folder: Path) -> Path:
    song = folder / "song.wav"
    vocals = folder / "separated" / "htdemucs" / "song" / "vocals.wav"
    if not vocals.exists() or vocals.stat().st_mtime <= song.stat().st_mtime:
        command = [sys.executable, "-m", "demucs", "-n", "htdemucs"]
        command += ["--two-stems", "vocals", "-o", str(folder / "separated"), str(song)]
        subprocess.run(command, check=True)
    return vocals


def load_16k(path: Path) -> np.ndarray:
    import julius
    import soundfile
    import torch

    audio, rate = soundfile.read(path, dtype="float32", always_2d=True)
    mono = torch.from_numpy(audio.mean(axis=1))
    return julius.resample_frac(mono, rate, 16_000).numpy()


def emissions(audio: np.ndarray) -> tuple[np.ndarray, dict[str, int]]:
    """Log probabilities per 20 ms frame, and the model's sound vocabulary."""
    import torch
    from huggingface_hub import hf_hub_download
    from transformers import Wav2Vec2ForCTC

    # Read the vocabulary directly: the tokenizer would require espeak.
    vocab_file = Path(hf_hub_download(MODEL, "vocab.json"))
    vocab = json.loads(vocab_file.read_text(encoding="utf-8"))
    device = "cuda" if torch.cuda.is_available() else "cpu"
    model = Wav2Vec2ForCTC.from_pretrained(MODEL)
    # Moved through the base class: transformers' own `to` is mistyped.
    torch.nn.Module.to(model, device).eval()

    def window_fn(chunk: np.ndarray) -> np.ndarray:
        x = torch.from_numpy(chunk).to(device)
        x = (x - x.mean()) / torch.sqrt(x.var(correction=0) + 1e-7)
        with torch.inference_mode():
            logits = model(x[None]).logits[0]
        return logits.log_softmax(dim=-1).cpu().numpy()

    return stitch(audio, window_fn), vocab


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, help="holds song.wav and lyrics.txt")
    folder = parser.parse_args(argv).folder

    missing = [n for n in ("song.wav", "lyrics.txt") if not (folder / n).is_file()]
    if missing:
        print(f"missing in {folder}: {', '.join(missing)}", file=sys.stderr)
        return 1
    if not words((folder / "lyrics.txt").read_text(encoding="utf-8-sig")):
        print(f"no words to align in {folder / 'lyrics.txt'}", file=sys.stderr)
        return 1

    syls = read_syllables(folder / "lyrics.txt")
    log_probs, vocab = emissions(load_16k(separate(folder)))
    tokens = [vocab[phone] for s in syls for phone in s.phones]
    rows = label_rows(syls, forced_align(log_probs, tokens, blank=vocab["<pad>"]))

    output = folder / "suggested.txt"
    write_labels(output, rows)
    doubtful = sum(label.endswith(" ?") for _, label in rows)
    print(f"{output}: {len(rows)} syllables, {doubtful} marked ?")
    return 0


if __name__ == "__main__":
    sys.exit(main())
