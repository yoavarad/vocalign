# Audio alignment test on one song (step 0, task 5)

Status: installed and smoke-tested, **not measured on the song**. The packages and weights below are downloaded (verified).
**Verified** = read on the publisher's page, read in the code, or measured here (2026-12-08). **Unverified** = not checked.

**Deliberate deviation from the step 0 plan:** the script is `evaluate.py`, not `align.py` (that name is the suggester's), and the true onsets are read from `labels.txt`, not `truth.txt`.
The session building the suggester is editing the plan to match (unverified).

## Limit, set before any measurement

**Median syllable onset error at most 150 ms** (proposed). Applied to each section and to all labels together.
The 90th percentile is reported but has no limit.

## Tools chosen

| Job | Tool | License | Download |
|---|---|---|---|
| Vocal separation | Demucs 4.1.0, model `htdemucs` ([repo](https://github.com/adefossez/demucs), [weights](https://huggingface.co/adefossez/HTDemucs)) | code MIT (verified); **weights license not clear**, says the author (verified) | package 0.1 MB, weights 84 MB (verified) |
| Forced alignment | torchaudio 2.8.0 `forced_align` with [`WAV2VEC2_ASR_LARGE_LV60K_960H`](https://docs.pytorch.org/audio/2.8/generated/torchaudio.pipelines.WAV2VEC2_ASR_LARGE_LV60K_960H.html) | torchaudio BSD; weights MIT (verified) | weights 1,262 MB (verified) |
| Pitch | [torchcrepe](https://github.com/maxrmorrison/torchcrepe) 0.0.24, `full` model | MIT (verified); no separate license stated for the weights (verified) | 72 MB, weights inside the package (size verified, contents unverified) |
| Syllable counts | cmudict 1.1.3 | package GPL-3.0-or-later (verified) | 0.9 MB (verified) |
| Runtime | PyTorch 2.8.0+cu126 | BSD-3-Clause (verified) | 2,915 MB (verified) |

Total download about **4.5 GB**: about 3.1 GB of packages (the other dependencies, such as scipy, numpy and llvmlite, are under 200 MB) plus 1.35 GB of model weights (estimate, unverified).
On disk: environment 6.9 GB in `data\venvs\audio`, weights and package cache 1.5 GB in `data\cache` (verified).

The aligner is trained on read speech, not singing (verified), so its accuracy on singing is exactly what this test measures.
It aligns letters, so syllable starts inside a word are placed from the spelling (verified in the code; how accurate that is, unverified).
If 6 GB or accuracy is a problem, `WAV2VEC2_ASR_BASE_960H` (378 MB, verified) is a smaller swap.

## What you do: correct the suggested labels

The true onsets are suggestions that you correct, not blind marking
(syllable label suggester, task 11, design dated 2026-12-08; verified). The earlier rule to mark before any prediction exists no longer applies.

All files are in `data\songs\someone_like_you_adele\`.

Audacity is **not installed** on this machine (checked 2026-12-08: no install folder, registry entry or Store package). Install it first from <https://www.audacityteam.org/download/>.

1. **Prepare `lyrics.txt`.** Put a header line such as `[verse]` or `[chorus]` above each section (it has none now, so results cannot be split by section). Check that every sung repeat is written out. Spell out numbers.
2. **Make the WAV.** Open the mp3 in Audacity, File > Export > Export as WAV, name it `song.wav`.
3. **Run the suggester** (task 11). It has its own environment, `data\spikes\audio\venv` (exists, Python 3.12.10, verified), not the one used here.
   Its code is not merged yet: run from its checkout, `C:\Users\yoava\Projects\vocalign\.ydk\worktrees\11`:

       $d = "C:\Users\yoava\Projects\vocalign\data"
       & $d\spikes\audio\venv\Scripts\python.exe spikes\audio\align.py $d\songs\someone_like_you_adele

   It writes `suggested.txt` into the song folder, replacing an earlier one; do not edit that file. Its first run downloads its models.
   Setup and details are in its `spikes\audio\README.md`. Command and behaviour are from that README, work in progress; not run here (unverified).
4. **Correct one verse and one chorus** (about 40 labels or more): open `song.wav`, File > Import > Labels > `suggested.txt`; drag, add or delete labels. A label marks where the syllable's first sound begins.
   Keep the label text form `word 2/2`; an added label needs it too. A trailing `?` (the suggester was unsure) may stay or go.
5. **Export:** File > Export > Export Labels, name it `labels.txt`, same folder.
   Before exporting for this test, delete the labels you did not check: an unchecked suggestion counts as truth otherwise.
6. **Check it** (from the folder holding `spikes\`):

       C:\Users\yoava\Projects\vocalign\data\venvs\audio\Scripts\python.exe spikes\audio\evaluate.py check someone_like_you_adele

It prints counts only, with row numbers of `labels.txt` for problems (verified on invented input):

- labels read, matched, marked `?`, unreadable and unmatched (nothing is dropped without being counted);
- labels rejected as too far from any suggestion (see below);
- labels whose syllable count differs from ours (only the first syllable of such a word is compared);
- how many labels you changed or added compared with `suggested.txt`.

Labels are matched to syllables by word and syllable number, in time order. Repeated text is told apart by the times in `suggested.txt`.
A label more than **2 s** from the suggested time is not matched (a judgment, not measured: wide enough for ordinary corrections, shorter than the usual gap between repeats; both unverified).
So a correction larger than that drops out of the error numbers, which makes them look better: read the rejected count.
A syllable with no suggested time may lie anywhere between its neighbours' times.
Without `suggested.txt`, `check` gives repeated text to the earliest occurrence with no limit, and `compare` refuses: predictions must not decide which repeat a label belongs to (verified).

## How far to trust the numbers

- The labels come from corrected suggestions, so the **measured error is optimistic**: small errors you do not notice stay in (unverified how large). Write this next to any number.
- The comparison is **partly circular**. The suggester and `evaluate.py` separate vocals with the same model (`htdemucs`; verified in both codes). They align with different weights (suggester: `facebook/wav2vec2-lv-60-espeak-cv-ft`, sounds; here: `WAV2VEC2_ASR_LARGE_LV60K_960H`, letters), but both are wav2vec 2.0 large models on LV-60, so they may err alike (unverified).
  Model names read from the task 11 work in progress on 2026-12-08 (verified); check again if it changed. If it ends up using the same alignment model too, the comparison is largely circular (judgment).
- Always report, with the results, how many of the compared labels you changed (`compare` prints it, per section). Few changes mean the table mostly measures agreement with the suggester.

## Running it

From the folder holding `spikes\`. The environment is installed; it and all caches are under the main checkout's `data\` (verified).

    $d = "C:\Users\yoava\Projects\vocalign\data"
    & $d\venvs\audio\Scripts\python.exe spikes\audio\evaluate.py run someone_like_you_adele
    & $d\venvs\audio\Scripts\python.exe spikes\audio\evaluate.py compare someone_like_you_adele

To rebuild the environment (Python 3.12; the existing one is 3.12.10, verified; these commands not rerun, unverified):

    py -3.12 -m venv $d\venvs\audio
    & $d\venvs\audio\Scripts\python.exe -m pip install -r spikes\audio\requirements-eval.txt

Only the direct packages are pinned; their indirect dependencies are not, so a rebuild may get other versions (verified from the file).
The PyTorch download timed out once here; fetching that wheel separately with resume worked.

**Offline:** `run` sets `HF_HUB_OFFLINE=1` and stops with a message if weights are missing. With all connections blocked it ran end to end on CPU from the cache, with no connection attempt (verified).
**Exception, first download only** (empty cache): `$env:HF_HUB_OFFLINE = "0"`, run once, then `Remove-Item Env:HF_HUB_OFFLINE`. The download path itself was not retried (unverified). Audio and lyrics are not sent anywhere (verified for the offline run).

`run` uses the GPU if one is visible; set `$env:CUDA_VISIBLE_DEVICES = "-1"` for CPU only (an empty value does not hide it).
It writes to `data\spikes\audio\<song>\`: `pred.txt` (onsets, as `line.word.syllable` numbers), `pitch.csv`, `report.txt`, `vocals.wav`, `backing.wav`,
and `inputs.json` (hashes of `lyrics.txt` and `song.wav`, written when the run finishes).
`check` and `compare` refuse if either file has changed since; `compare` also refuses without a finished run (verified).

## What the repeat check does

Forced alignment places every printed word somewhere, even if the audio does not match.
So the script also decodes the vocals freely (in memory) and reports, by line number (verified in the code):

- lines heard more or fewer times than printed (a chorus printed once and sung three times shows as "printed 1, heard 3");
- stretches of 4 s or more with vocal sound but no printed word nearby;
- the five lines with the lowest alignment score.

Lines under 10 letters are not checked (verified). Free decoding of singing may miss lines, so "heard fewer" is weak evidence (unverified).
If it reports an extra repeat, fix `lyrics.txt`, run the suggester and `run` again, and correct the new suggestions.

## Tested so far

- `evaluate.py selftest` passes (verified): label parsing and matching (added, deleted, repeated and differently split labels), the distance limit, refusing changed inputs and a missing `suggested.txt`, counting changed labels, section splitting, error numbers, repeat detection including the printed-once, sung-three-times case, uncovered vocal spans. Invented text only.
- `run`, `check` and `compare` on an invented song folder (8 s of noise, made-up labels), CPU, connections blocked; missing weights give the message (verified). Not yet run on labels from the real suggester.
- End to end on CPU (verified): 15 s of invented text spoken by the local Windows voice, mixed with a synthetic chord and clicks, with one line printed once and spoken three times.
  - `run` and `compare` completed (separation, alignment, pitch); this was before the label format changed and hyphens began to split words.
  - Against the voice engine's word times (16 word starts): median error 53 ms, 90th percentile 100 ms, median signed +53 ms (late).
  - The repeat check reported "printed 1, heard 3". The last word of that line was still stretched into a later repeat (one error far over the limit), so fix a reported mismatch before trusting the numbers.
  - Pitch gave a value for all 30 syllables; accuracy not checked.
- This is clear synthetic speech and says nothing about accuracy on singing (unverified).
- GPU run and memory use on 6 GB: not tried (unverified).
- `forced_align` is deprecated, to be removed in torchaudio 2.9 (verified from its warning): keep the 2.8.0 pin.

## Results

Not measured yet.

Optimistic: the labels are corrected suggestions (see "How far to trust the numbers").

| section | n | changed by user | median ms | p90 ms | median signed ms (+ = late) | over limit | result |
|---|---|---|---|---|---|---|---|

- Labels changed by the user, and labels unmatched or rejected:
- Listening notes, separation (`vocals.wav`, `backing.wav` in the song's output folder: backing vocals or reverb left):
- Listening notes, pitch:
- Repeat mismatches:
- What would need hand-fixing, and estimated minutes:
