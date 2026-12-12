"""Throwaway spike: keep the 7B resident on the GPU while measure.py times the story models.

Run with the translator dependency group (`uv sync --group translator`), env VOCALIGN_LLM_MODEL and LLAMA_CPP_LIB_PATH set:
    python -I hold_7b.py idle STOPFILE   # load, then wait
    python -I hold_7b.py busy STOPFILE   # load, then generate in a loop (GPU decoding, its CPU threads busy)
Prints "ready" once loaded; exits when STOPFILE exists. Prompt invented; nothing is sent anywhere.
"""
import os
import sys
import time
from pathlib import Path

from vocalign.models.llama_cpp_adapter import LlamaCppModel, free_gpu_mib, instruct_prompt
from vocalign.models.settings import ModelSettings, Sampling


def main() -> None:
    mode, stop = sys.argv[1], Path(sys.argv[2])
    model = LlamaCppModel.load(ModelSettings.from_env(os.environ))
    print("ready", model.offloaded_layers, "free MiB", free_gpu_mib(), flush=True)
    prompt = instruct_prompt("Write a short poem about a bus in the rain.")
    seed, made = 0, 0
    while not stop.exists():
        if mode == "busy":
            model.generate(prompt, Sampling(max_tokens=64, seed=seed))
            seed, made = seed + 1, made + 1
        else:
            time.sleep(0.5)
    print("stopped after", made, "generations", flush=True)


if __name__ == "__main__":
    main()
