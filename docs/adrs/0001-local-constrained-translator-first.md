# ADR 0001: Local constrained translator first, behind a pluggable interface

## Status
Accepted, 2026-12-05.

## Context
Three ways to write the Hebrew: cloud LLM with generate-and-check, constrained writing on a local model, or fine-tuning.

## Decision
Start with a local model, for easier building and testing: first a generate-and-filter baseline, then constraints applied during writing. Keep the translator behind a generic interface so a cloud generate-and-check translator can be plugged in.

## Alternatives
- Cloud generate-and-check first: faster to good output, but costs per call. Deferred.
- Fine-tuning: no dataset.

## Consequences
The scorer and song model must not depend on any particular translator. Local model quality on 6 GB is a risk checked early.
