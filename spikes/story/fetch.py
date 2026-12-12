"""Throwaway spike: download the story model candidates at pinned revisions (docs/research/story-models.md).

Never imported by product code. Stdlib and curl only. Downloads data files only (ONNX graph, tokenizer, config, model card);
no code or pickle files. Sends a generic User-Agent and nothing else.
    python -I fetch.py
Files go to data/spikes/models/story/<key>/ (git-ignored). Prints size and SHA-256 per file.
"""
import hashlib
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
# data/ is git-ignored and lives in the main checkout, also when run from a worktree.
DATA = next(p / "data" for p in HERE.parents if (p / "data").is_dir()) / "spikes" / "models" / "story"
UA = {"User-Agent": "generic-client"}

TOKENIZER = ["config.json", "tokenizer.json", "tokenizer_config.json", "special_tokens_map.json", "README.md"]
CANDIDATES = {
    "nli-deberta-v3-xsmall": ("cross-encoder/nli-deberta-v3-xsmall", "a150876415327c80daeff35ca6f68f5ed8cf5c24",
                              ["onnx/model.onnx", *TOKENIZER]),
    "nli-minilm2-l6-h768": ("cross-encoder/nli-MiniLM2-L6-H768", "b95119ce93d3e065de6214e38cd4a97b0f2f2c6d",
                            ["onnx/model.onnx", *TOKENIZER]),
    "nli-deberta-v3-small-q": ("cross-encoder/nli-deberta-v3-small", "fa2804872c3b4bd748f38c0185cc85775361e735",
                               ["onnx/model_quint8_avx2.onnx", *TOKENIZER]),
    "all-minilm-l6-v2": ("sentence-transformers/all-MiniLM-L6-v2", "1110a243fdf4706b3f48f1d95db1a4f5529b4d41",
                         ["onnx/model.onnx", "1_Pooling/config.json", *TOKENIZER]),
    "bge-small-en-v1.5": ("BAAI/bge-small-en-v1.5", "5c38ec7c405ec4b44b94cc5a9bb96e735b38267a",
                          ["onnx/model.onnx", "1_Pooling/config.json", *TOKENIZER]),
}


def expected_sha(repo: str, rev: str) -> dict[str, str]:
    url = f"https://huggingface.co/api/models/{repo}/revision/{rev}?blobs=true"
    cmd = ["curl", "-sSfL", "--retry", "5", "--retry-all-errors", "-A", UA["User-Agent"], url]
    info = json.loads(subprocess.run(cmd, capture_output=True, check=True).stdout)
    return {s["rfilename"]: s["lfs"]["sha256"] for s in info["siblings"] if s.get("lfs")}


def main() -> None:
    for key, (repo, rev, files) in CANDIDATES.items():
        want = expected_sha(repo, rev)
        out = DATA / key
        print(f"== {key} {repo}@{rev}")
        for name in files:
            dest = out / name
            if not dest.exists():
                dest.parent.mkdir(parents=True, exist_ok=True)
                url = f"https://huggingface.co/{repo}/resolve/{rev}/{name}"
                part = dest.with_name(dest.name + ".part")
                # curl, not urllib: urllib's connection was reset on most redirected requests here.
                cmd = ["curl", "-sSfL", "--retry", "5", "--retry-all-errors", "-A", UA["User-Agent"], "-o", str(part), url]
                if subprocess.run(cmd).returncode != 0:
                    sys.exit(f"download failed: {key}/{name}")
                part.replace(dest)
            sha = hashlib.sha256(dest.read_bytes()).hexdigest()
            if name in want and want[name] != sha:
                sys.exit(f"SHA-256 mismatch for {key}/{name}: {sha} != {want[name]}")
            check = "lfs-match" if name in want else "no-lfs"
            print(f"  {name}\t{dest.stat().st_size}\t{sha}\t{check}")


if __name__ == "__main__":
    main()
