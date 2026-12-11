# ADR 0008: Step 1 stack

## Status
Accepted, 2026-12-11 (user approved; package manager changed to uv).

## Context
Step 1 is the first product code: a Python library with a small command line, on Windows 11 with Python 3.12. The repository already configures ruff, ty and pytest. The step 0 spikes used pip with requirements files.

## Decision
Python 3.12; one package with a pyproject file, managed with uv (uv.lock committed, `uv sync` for setup, `uv run` for commands); Pydantic 2 for reading and validating JSON files; renikud-onnx 0.1.1 on onnxruntime (CPU build) for the sound tool; the standard library's argument parser for the command line; pytest for tests, ruff for lint and formatting, ty for types. No other runtime dependencies.

## Alternatives
- pip with requirements files, as in the step 0 spikes: no lock file, slower; the spikes keep their own venvs and are not migrated.
- Standard-library dataclasses with hand-written validation: no dependency, but listing every problem with its location in the file is more code.
- Typer or Click for the command line: nicer help, an extra dependency for two commands.

## Consequences
Later steps add the translator's model runtime as a separate dependency group. Changing the validation library later touches only the song module.
