# Setting up the ReNikud sound tool

The Hebrew sound tool (ydk:lib:phonology/renikud) runs on the CPU, in-process. Setup uses the network once; after that nothing leaves the machine.

1. Install the pinned packages (`renikud-onnx` 0.1.1, `onnxruntime` 1.32.0, CPU build): `uv sync`.
2. Download the pinned model revision once into a folder outside `data/`:

   ```
   uv run python -c "from huggingface_hub import hf_hub_download as d; print(d('renikud/renikud', 'model.onnx', revision='a59c632', local_dir='C:/Users/<you>/.cache/vocalign/renikud-a59c632'))"
   ```

   `huggingface_hub` comes with `renikud-onnx`; the adapter never calls it. The file is about 20.6 MB.
3. Point `VOCALIGN_RENIKUD_MODEL` at the downloaded `model.onnx`, for example in PowerShell: `setx VOCALIGN_RENIKUD_MODEL C:\Users\<you>\.cache\vocalign\renikud-a59c632\model.onnx` (new shells pick it up).

If the package or the model file is missing, or the tool fails during a call, commands stop with `PHONOLOGY_UNAVAILABLE` and exit code 3.

The real-model tests are opt-in: `uv run pytest -m renikud`. Without the model they are skipped with a reason; CI never runs them.
