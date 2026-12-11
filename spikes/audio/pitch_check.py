"""Throwaway spike: write a stereo file (vocals left, sine tones right) to check pitch.csv by ear."""

import csv
import math
import sys
from pathlib import Path

import numpy as np
import soundfile as sf


def read_rows(path: Path) -> list[tuple[float, float | None]]:
    rows: list[tuple[float, float | None]] = []
    with path.open(newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            raw = (r.get("midi") or "").strip()
            midi = float(raw) if raw else math.nan
            rows.append((float(r["onset_s"]), None if math.isnan(midi) else midi))
    return sorted(rows, key=lambda x: x[0])


def render_tones(rows: list[tuple[float, float | None]], sr: int, n: int) -> tuple[np.ndarray, int, int]:
    out = np.zeros(n, dtype=np.float64)
    fade = int(0.01 * sr)
    written = skipped = 0
    for i, (onset, midi) in enumerate(rows):
        if midi is None:
            skipped += 1
            continue
        gap = rows[i + 1][0] - onset if i + 1 < len(rows) else 0.6
        dur = min(max(gap, 0.05), 0.6)
        start = int(round(onset * sr))
        length = min(int(round(dur * sr)), n - start)
        if start < 0 or length <= 0:
            skipped += 1
            continue
        freq = 440.0 * 2 ** ((midi - 69) / 12)
        tone = 0.3 * np.sin(2 * np.pi * freq * np.arange(length) / sr)
        f = min(fade, length // 2)
        if f > 0:
            ramp = np.linspace(0.0, 1.0, f)
            tone[:f] *= ramp
            tone[-f:] *= ramp[::-1]
        out[start : start + length] += tone
        written += 1
    return out, written, skipped


def main() -> None:
    folder = Path(sys.argv[1])
    vocals, sr = sf.read(str(folder / "vocals.wav"), dtype="float64", always_2d=True)
    left = vocals.mean(axis=1)
    peak = np.abs(left).max()
    if peak > 0:
        left = left / peak * 0.9
    right, written, skipped = render_tones(read_rows(folder / "pitch.csv"), sr, len(left))
    out_path = folder / "pitch_check.wav"
    sf.write(str(out_path), np.column_stack([left, np.clip(right, -1.0, 1.0)]), sr, subtype="PCM_16")
    tones = np.clip(right, -1.0, 1.0)
    tpeak = np.abs(tones).max()
    if tpeak > 0:
        tones = tones / tpeak * 0.9
    only_path = folder / "pitch_only.wav"
    sf.write(str(only_path), tones, sr, subtype="PCM_16")
    primary_path = folder / "pitch_primary.wav"
    mix = tones + 0.2 * left
    sf.write(str(primary_path), mix / max(np.abs(mix).max(), 1e-9) * 0.9, sr, subtype="PCM_16")
    print(f"tones written: {written}")
    print(f"skipped: {skipped}")
    print(f"output: {out_path}")
    print(f"output: {only_path}")
    print(f"output: {primary_path}")


if __name__ == "__main__":
    main()
