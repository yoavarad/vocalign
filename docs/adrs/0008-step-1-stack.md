# ADR 0008: Step 1 stack

## Status
Proposed, 2026-12-11; awaiting the user's approval.

## Context
Step 1 is the first product code: a Python library with a small command line, on Windows 11 with Python 3.12. The repository already configures ruff, ty and pytest. The step 0 spikes used pip with requirements files.

## Decision
Python 3.12; one package with a pyproject file, installed with pip into a virtual environment; Pydantic 2 for reading and validating JSON files; renikud-onnx 0.1.1 on onnxruntime (CPU build) for the sound tool; the standard library's argument parser for the command line; pytest, ruff and ty for tests, lint and types. No other runtime dependencies.

## Alternatives
- uv as package manager: faster, but the spikes and the user's environment use pip.
- Standard-library dataclasses with hand-written validation: no dependency, but listing every problem with its location in the file is more code.
- Typer or Click for the command line: nicer help, an extra dependency for two commands.

## Consequences
Later steps add the translator's model runtime as a separate dependency group. Changing the validation library later touches only the song module.
