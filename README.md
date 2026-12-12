# vocalign

A project to translate English songs into Hebrew lyrics that can be sung on the original melody. A personal project: it runs on your own machine, and song files stay there.

## Status

| Part | State |
|---|---|
| Step 0: research | Done. |
| Step 1: song model, Hebrew phonology, scorer | Built. One accuracy bar failed (below). |
| Step 2: local translator, soft scores, picking, ratings | Being built. |

What does not work yet:

- **There is no `vocalign translate` command.** It is task #109 ([PR #129](https://github.com/yoavarad/vocalign/pull/129), not merged). The translator, scoring, picking and ratings code exist as library parts only.
- The real-model run on a practice verse and the singing test have not happened.
- **Optional-syllable accuracy failed its 95% bar** (31 of 115 words, [results](docs/research/phonology.md)). The reworked rules ([ADR 0010](docs/adrs/0010-optional-form-rules-v2.md)) are implemented but not measured: they wait for a new hand-checked test set.
- Lyrics sheets, audio analysis and karaoke output are later steps. The song model is written by hand.

## Setup

Needs [uv](https://docs.astral.sh/uv/) and Python 3.12.

```powershell
uv sync
```

`vocalign score` and `vocalign phonology-test` also need the ReNikud sound tool model, set in `VOCALIGN_RENIKUD_MODEL`: follow [docs/setup-renikud.md](docs/setup-renikud.md).

### Step 2 models (optional)

Only the opt-in `llm` and `story` tests use these today. The translator is developed on Windows with a 6 GB NVIDIA GPU.

```powershell
uv sync --group translator
```

| Variable | Points at |
|---|---|
| `VOCALIGN_LLM_MODEL` | The DictaLM 2.0 7B `Q4_K_M` GGUF file ([models](docs/research/models.md)). |
| `LLAMA_CPP_LIB_PATH` | The folder of llama.cpp release libraries, b12387 ([why](docs/research/models.md#cpu-library)). |
| `VOCALIGN_NLI_MODEL` | `onnx/model.onnx` of the NLI model ([story models](docs/research/story-models.md)). |
| `VOCALIGN_EMBED_MODEL` | `onnx/model.onnx` of the embedding model ([story models](docs/research/story-models.md)). |

For the two story models, keep the repository layout: `tokenizer.json` (and, for the NLI model, `config.json`) sits one folder above `onnx/`. Exact revisions are in the research files. A plain `uv sync` removes the `translator` group again.

## Usage

Score a Hebrew draft against a song model. Both files are JSON; this example is invented.

`song.json`:

```json
{
  "format_version": 1,
  "title": "Invented Example",
  "voice": {"singer": "female", "addressee": "male"},
  "sections": [
    {
      "id": "verse",
      "name": "Verse",
      "lines": [
        {
          "id": "v-l1",
          "english": "good day",
          "slots": [
            {"english_syllable": "good", "notes": [{"pitch": 64, "onset": 0.0, "length": 0.5}], "strength": "normal", "phrase_start": true},
            {"english_syllable": "day", "notes": [{"pitch": 62, "onset": 0.5, "length": 1.0}], "strength": "strong"}
          ]
        }
      ]
    }
  ]
}
```

`draft.json`:

```json
{"format_version": 1, "lines": {"v-l1": "יום טוב"}}
```

```powershell
uv run vocalign score song.json draft.json
```

The JSON report goes to stdout (`--out report.json` writes a file instead) and a summary to stderr:

```
lines: 1 pass, 0 fail, 0 unreadable, 0 accepted_locked; rhyme groups dropped: 0; soft penalty total: 0.0
```

`--preset` picks the scoring weights (default and only one: `song-feel`). The file format is in [the song model spec](docs/specs/song-model.md).

`uv run vocalign phonology-test TEST_SET.json` measures the sound tool and form rules on a hand-checked set.

Exit codes: 0 ok, 1 internal error, 2 invalid input, 3 sound tool unavailable, 4 language or story model unavailable (not reachable from the current commands). `--debug` prints the traceback of internal errors.

## Tests

```powershell
uv run pytest
uv run ruff check
uv run ruff format --check
uv run ty check
```

Tests that need real models are deselected by default and never run in CI. They are skipped, with a reason, when the model paths are not set; `llm` tests fail rather than skip if the `translator` group or the GPU is missing.

| Marker | Run | Needs |
|---|---|---|
| `renikud` | `uv run pytest -m renikud` | `VOCALIGN_RENIKUD_MODEL` |
| `llm` | `uv run pytest -m llm` | `translator` group, `VOCALIGN_LLM_MODEL`, `LLAMA_CPP_LIB_PATH`, the GPU |
| `story` | `uv run pytest -m story` | `translator` group, `VOCALIGN_NLI_MODEL`, `VOCALIGN_EMBED_MODEL` |

## Privacy

- Real lyrics, song models of real songs, audio and ratings are never committed. Keep them under `data/` (git-ignored, as are `/ratings/` and common audio files).
- Tests, docs and commits use invented, generic words only. No lyrics of real songs.
- Network use is for installing packages and downloading models. The design allows a cloud translator as a fallback ([ADR 0002](docs/adrs/0002-melody-bends-and-cloud-fallback.md)); none is built.

## Layout

| Path | What |
|---|---|
| `src/vocalign/song/` | Song model and draft loading |
| `src/vocalign/phonology/` | Hebrew sounds, syllables, optional forms |
| `src/vocalign/scorer/` | Hard rules, rhyme, penalties, presets |
| `src/vocalign/models/` | Local language model adapter |
| `src/vocalign/softscore/` | Naturalness and story floor |
| `src/vocalign/translator/`, `translate/` | Translator contract, local translator, section pipeline, repair |
| `src/vocalign/picker/`, `ratings/` | Candidate picking, ratings file |
| `spikes/` | Throwaway research scripts |
| `tests/` | Tests and invented fixtures |

## Documents

[docs/README.md](docs/README.md) indexes the specs, decision records (ADRs) and research. [CONTEXT.md](CONTEXT.md) defines the project's terms.
