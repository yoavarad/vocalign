# Syllable label suggester (spike)

Suggests where each sung English syllable starts. You only correct the suggestions.

## Setup

From the repository root. The environment lives under `data/`, outside git.

```bash
uv venv data/spikes/audio/venv --python 3.12
uv pip install --python data/spikes/audio/venv -r spikes/audio/requirements.txt --index-strategy unsafe-best-match
data/spikes/audio/venv/Scripts/python -c "import torch; print(torch.cuda.is_available())"
```

The last command should print `True`. Without a GPU the tool still runs, slowly.
The first run downloads the Demucs and phoneme models.

## Run

The song folder holds `song.wav` and `lyrics.txt`.

```bash
data/spikes/audio/venv/Scripts/python spikes/audio/align.py data/songs/<name>
```

It writes `suggested.txt` in the song folder, replacing an earlier one. It never writes `labels.txt`.
Separated vocals are kept in `separated/` and reused until `song.wav` changes.

`lyrics.txt` must match what is sung, repeats included. Lines such as `[chorus]` are ignored.
Write numbers out as words.

## Correct the labels in Audacity

1. Open `song.wav`.
2. File > Import > Labels, choose `suggested.txt`.
3. Drag, add or delete labels.
4. File > Export > Export Labels, save as `labels.txt`.

A label such as `settled 2/2` is the second of two syllables. `?` means the word was guessed
(not in the dictionary) or matched the audio poorly. A long run of wrong `?` labels usually
means `lyrics.txt` does not match what is sung. A label without `?` can still be wrong.

## Tests

```bash
python -m pytest spikes/audio -v
```
