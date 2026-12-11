# Audio alignment test on one song (step 0, task 5)

Status: **measured on the song (2026-12-11): every section passes the 150 ms limit, with an optimistic caveat** (see Results). The packages and weights below are downloaded (verified).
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

1. **Prepare `lyrics.txt`.** Put a header line such as `[verse]` or `[chorus]` above each section (without them results cannot be split by section; done for the practice song). Check that every sung repeat is written out. Spell out numbers.
2. **Make the WAV.** Open the mp3 in Audacity, File > Export > Export as WAV, name it `song.wav`.
3. **Run the suggester** (task 11). It has its own environment, `data\spikes\audio\venv` (exists, Python 3.12.10, verified), not the one used here.
   Its code is not merged yet: run from its checkout, `C:\Users\yoava\Projects\vocalign\.ydk\worktrees\11`:

       $d = "C:\Users\yoava\Projects\vocalign\data"
       & $d\spikes\audio\venv\Scripts\python.exe spikes\audio\align.py $d\songs\someone_like_you_adele

   It writes `suggested.txt` into the song folder, replacing an earlier one; do not edit that file. Its first run downloads its models.
   Setup and details are in its `spikes\audio\README.md`. Command and behaviour are from that README, it produced the practice song's `suggested.txt` (417 labels, verified by count).
4. **Correct one verse and one chorus** (about 40 labels or more; for the practice song the user corrected the whole song): open `song.wav`, File > Import > Labels > `suggested.txt`; drag, add or delete labels. A label marks where the syllable's first sound begins.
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
- `run`, `check` and `compare` on an invented song folder (8 s of noise, made-up labels), CPU, connections blocked; missing weights give the message (verified). Run on the real song with the user's corrected labels on 2026-12-11: see Results.
- End to end on CPU (verified): 15 s of invented text spoken by the local Windows voice, mixed with a synthetic chord and clicks, with one line printed once and spoken three times.
  - `run` and `compare` completed (separation, alignment, pitch); this was before the label format changed and hyphens began to split words.
  - Against the voice engine's word times (16 word starts): median error 53 ms, 90th percentile 100 ms, median signed +53 ms (late).
  - The repeat check reported "printed 1, heard 3". The last word of that line was still stretched into a later repeat (one error far over the limit), so fix a reported mismatch before trusting the numbers.
  - Pitch gave a value for all 30 syllables; accuracy not checked.
- This is clear synthetic speech and says nothing about accuracy on singing (unverified).
- GPU run and memory use on 6 GB: see the JamendoLyrics check below.
- `forced_align` is deprecated, to be removed in torchaudio 2.9 (verified from its warning): keep the 2.8.0 pin.

## Results

Measured 2026-12-11, GPU, one run (verified). The user corrected the whole song, not one verse and one chorus: 417 labels in about 50 minutes.

Optimistic: the labels are corrected suggestions (see "How far to trust the numbers").

| section | n | changed by user | median ms | p90 ms | median signed ms (+ = late) | over limit | result |
|---|---|---|---|---|---|---|---|
| 1:verse | 100 | 7 | 20 | 120 | +0 | 8 | pass |
| 2:chorus | 57 | 2 | 20 | 228 | +20 | 8 | pass |
| 3:verse | 86 | 3 | 40 | 152 | +10 | 9 | pass |
| 4:chorus | 44 | 12 | 30 | 280 | +20 | 8 | pass |
| 5:verse | 30 | 2 | 20 | 102 | +0 | 0 | pass |
| 6:chorus | 43 | 4 | 20 | 136 | +0 | 4 | pass |
| 7:chorus | 57 | 4 | 40 | 280 | +20 | 13 | pass |
| ALL | 417 | 34 | 20 | 185 | +11 | 50 | pass |

"Over limit" counts syllables more than 150 ms off (50 of 417, 12 %). The 90th percentile goes over 150 ms in four of seven sections. Choruses together are worse than verses together (over limit 33 of 201, 16 %, against 17 of 216, 8 %; verified), but not every chorus is worse than every verse.

- **Labels changed by the user:** 34 of 417 (8 %); all 417 matched; none unreadable, unmatched or rejected as more than 2 s away; none split differently from ours. 140 labels still carry the suggester's `?` (verified); the user reports checking the whole song by ear, so these were checked too (user report). Error on `?` labels separately: not measured.
  So the table mostly measures agreement with the suggester, which the user accepted unchanged 383 times.
- **Split by changed and unchanged labels** (verified, extra script, numbers only):

  | labels | n | median ms | p90 ms | within 150 ms |
  |---|---|---|---|---|
  | unchanged suggestions | 383 | 20 | 160 | 90 % |
  | changed by the user | 34 | 43 | 868 | 71 % |
  | how far the user moved those 34 from the suggestion | 34 | 173 | 956 | 44 % |

  On the 34 labels the user moved, `evaluate.py` is closer to the truth (median 43 ms) than the suggester was (173 ms). These are the least circular numbers here, but only 34, and chosen because the suggester was wrong there.
- **Repeat mismatches:** the repeat check flagged 14 line groups: 13 "heard fewer" or "not recognised" and one line "sung more often than printed" (3 times instead of 1). The user listened to and labelled the whole song, all labels matched within 2 s, and that line's section has 4 over-limit syllables, so an unprinted repeat would most likely have shown up as audio with no label (judgment). Not checked: an extra sung repeat, if real, is simply not scored. **Resolved (2026-12-11):** the user listened there and confirmed `song.wav` matches `lyrics.txt` exactly, so the flag was a decoding error and no repeat is unscored (user report).
  The repeat check is weak evidence on this song: 13 of 14 flags are lines heard fewer times than printed or not at all (verified), and the user's labels cover all printed lines, so those flags are most likely decoding misses (judgment).
  Lowest alignment scores: 5 lines, all in choruses (mean score 0.10 to 0.28; verified, `run` output).
- **Pitch:** a value for 416 of 417 syllables, MIDI 51.9 to 75.6 (about E3 to E5), median 62.0; median voiced share of a syllable 0.89, 13 syllables under 0.5 (verified). Accuracy not checked.
- **Listening notes, separation** (`vocals.wav`, `backing.wav` in `data\spikes\audio\someone_like_you_adele\`): the user found both split well ("split great", 2026-12-11; one listener, no detail on reverb or backing voices).
- **Listening notes, pitch:** the user listened to the first verse and chorus as tones (`spikes/audio/pitch_check.py` writes `pitch_only.wav`, tones alone, and `pitch_primary.wav`, tones loud with vocals quiet; that file clipped slightly where both were loud, fixed after listening). Mostly follows the melody, some off notes; about 90 % right by feel, not counted (user, 2026-12-11). Octave errors not reported separately.
  For step 1 this means about one syllable in ten may get a wrong target note; worth a check by ear per song (judgment).
- **What would need hand-fixing:** about 12 % of syllables are more than 150 ms off, worst in choruses. Reviewing and correcting a whole song of about 4:35 took the user about 50 minutes, starting from the suggester's labels (verified, user's report).
  If `evaluate.py`'s alignment were the starting point instead, fewer moves would likely be needed (judgment from the 34 changed labels).

**Verdict:** pass against the limit set before measuring (median at most 150 ms per section; all medians 20 to 40 ms).
Weaker than it looks: the truth is mostly accepted suggestions, and the tail is not small (p90 185 ms overall, up to 280 ms in choruses). JamendoLyrics (median 40 ms on word onsets of 20 other songs, not syllables) agrees on the typical word. The aligner places most syllables of this song within the limit; some hand-fixing per song remains, more in choruses (judgment).

## Independent check: JamendoLyrics, word onsets (2026-12-08)

Script `spikes/audio/jamendo.py` (throwaway). It calls `evaluate.py`'s own `run` unchanged on the 20 English songs of [JamendoLyrics](https://huggingface.co/datasets/jamendolyrics/jamendolyrics) (local copy, 5693 annotated words, 72 minutes) and compares each predicted word onset with the annotated `word_start`.
"Separated" is the real pipeline. "Mix" skips separation and aligns the unseparated song. No setting or offset was tuned on this set (verified: nothing was changed after seeing numbers). All numbers below are measured here (verified).

| pooled | words | not aligned | median ms | p90 ms | within 150 ms % | within 300 ms % | over 1 s | median signed ms (+ = late) |
|---|---|---|---|---|---|---|---|---|
| separated | 5693 | 0 | 40 | 181 | 87.2 | 93.8 | 171 | +22 |
| mix | 5693 | 0 | 54 | 3295 | 71.3 | 78.1 | 869 | +27 |

- **Pooled median 40 ms against the 150 ms limit**, which was set for syllables of the user's song; this is words of other songs, so it is not a pass of the Task 5 test.
- 19 of 20 songs have a median of at most 150 ms (the other: 152 ms). With the mix: 15 of 20.
- The typical word is close, but the tail is not: 171 words (3.0 %) are more than 1 s off, 126 of them in four songs; one song has a p90 of about 11 s.
- Separation mainly removes large errors: p90 3295 to 181 ms, words over 1 s 869 to 171. With the mix, two songs lose most of the alignment (median 16 s and 33 s).
- Predictions lean late by a median of 22 ms. Not corrected. The cause is unknown (annotation convention, aligner, or MP3 decoder delay; unverified).
- No word was left unaligned and no song failed. This is no quality sign: forced alignment places every word somewhere.
- 52 words are not in CMUdict. That only affects syllable splitting inside a word, not the word onsets measured here (verified in the code).

| song | words | median ms | p90 ms | within 150 / 300 ms % | median signed ms | mix: median ms | mix: within 150 ms % |
|---|---|---|---|---|---|---|---|
| Avercage - Embers | 189 | 152 | 1704 | 49 / 66 | +89 | 16007 | 3 |
| Color Out - Falling Star | 224 | 115 | 259 | 66 / 92 | +111 | 169 | 46 |
| Cortez - Feel  Stripped | 355 | 42 | 143 | 90 / 98 | +28 | 45 | 89 |
| Explosive Ear Candy - Like The Sun | 265 | 36 | 115 | 94 / 98 | +2 | 56 | 68 |
| HILA - Give Me the Same | 322 | 51 | 260 | 84 / 92 | +31 | 57 | 76 |
| JASON MILLER - CROWD PLEASER | 521 | 31 | 88 | 98 / 100 | +11 | 31 | 97 |
| Kinematic - Peyote | 147 | 49 | 261 | 84 / 90 | +3 | 119 | 53 |
| LUNABLIND - Vision  Radio Edit | 288 | 36 | 97 | 97 / 100 | +22 | 47 | 84 |
| Lower Loveday - Is It Right | 212 | 50 | 167 | 88 / 95 | +29 | 293 | 44 |
| Moon I Mean - Wrong Concept | 272 | 38 | 127 | 92 / 98 | +11 | 96 | 59 |
| Pure Mids - The Leader | 114 | 107 | 11137 | 57 / 67 | +61 | 32982 | 27 |
| Quentin Hannappe - Keep On | 175 | 29 | 96 | 97 / 98 | +8 | 36 | 85 |
| Ridgway - Fire Inside | 304 | 37 | 343 | 80 / 89 | +13 | 78 | 60 |
| Rxbyn - Bad Side | 440 | 39 | 157 | 89 / 95 | +22 | 43 | 84 |
| Slingshot Miracle - Whistler | 162 | 44 | 246 | 83 / 93 | +28 | 122 | 52 |
| Songwriterz - Back In Time | 238 | 28 | 155 | 89 / 97 | +8 | 82 | 61 |
| The.madpix.project - One Way Street | 183 | 37 | 160 | 88 / 98 | +23 | 60 | 69 |
| The Rinn - Voices  2017 Version | 203 | 37 | 153 | 89 / 97 | +13 | 351 | 41 |
| Tom Orlando - The One  feat. Tina G | 498 | 34 | 2621 | 81 / 85 | +17 | 35 | 79 |
| Wordsmith - The Statement | 581 | 27 | 84 | 99 / 100 | +24 | 29 | 97 |

**6 GB GPU (RTX 4050 Laptop):** all 20 whole songs fitted. Peak PyTorch memory, allocated / reserved: separation 630 / 1710 MiB, alignment 2048 / 2190 MiB, pitch 1407 / 1690 MiB (verified).
The models run one after another, not together; `nvidia-smi` showed about 2.3 GB during one spot check (single observation, not saved). Chunking is `evaluate.py`'s own: Demucs splits the song into segments (`split=True`), the aligner takes 30 s windows with 2 s of context, forced alignment runs once over the whole song on CPU, pitch uses batches of 512 frames (verified in the code).
**Run time:** separated 925 s (about 15 minutes, 4.7 times faster than real time, including pitch and reloading the models for each song); mix 200 s (no separation, no pitch) (verified).

Limits:

- Word onsets only. A word onset is also its first syllable's onset; syllables inside words are **not** measured, and those are placed from the spelling.
- Not the user's song, and the 20 songs may not resemble it (unverified).
- Whether the annotators marked the first consonant or the vowel is not checked; the dataset README does not say (unverified). Annotation accuracy itself is not checked.
- The aligner was given the dataset's own word list (not checked against the audio); a hand-typed `lyrics.txt` with missing repeats would likely do worse (unverified).
- One run only. Demucs uses a random time shift by default, so a rerun may differ slightly (unverified).

Rerun (offline, `$d` as above): `& $d\venvs\audio\Scripts\python.exe spikes\audio\jamendo.py run`. Output is in `data\spikes\audio\jamendo\` (`summary.txt` has both full per-song tables).
