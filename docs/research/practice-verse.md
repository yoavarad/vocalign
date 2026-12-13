# Practice-verse run

Step 2 checkpoint (`ydk:test:translator/practice-verse.e2e`, cases run, time and memory). Numbers only.

## 2026-12-13

Default settings (40 drafts) on one 10-line verse of the practice song, RTX 3060 Laptop (6 GB), no GPU memory in use before the run. The song model was built by an agent from the user's syllable labels and a pitch tracker, and approved by the user (user report); its pitches were not measured against a reference (unverified).

| Measure | Result | Limit |
|---|---|---|
| Time, total | 1447.9 s | 600 s (`ydk:nfr:translator/verse-time`): **over** |
| Peak GPU memory | 4672 MiB | 5300 MiB (`ydk:nfr:models/gpu-memory`): within |
| Pass share | 0.0760 (19 of 250 candidate lines) | none |

All figures below are verified (printed by the harness or read from the run's files).

- Time by phase: drafts 1032.6 s, scoring 269.8 s, repair 103.0 s, picking 0.4 s, final 13.1 s. Drafting alone is over the limit.
- Drafts: 40 requested, 25 usable. Unusable: 12 wrong line count, 3 cut off, 0 Latin letters, 0 empty line.
- Repair: 3 tried, 1 rescued.
- Delivered verse, re-scored with `vocalign score`: 8 of 10 lines pass, 2 fail (the 2 flagged lines), 3 rhyme groups dropped.
- Story check: suspect "lost" yes, "reversed" no.

The limits and the drafts default are unchanged. They are to be revisited with the user.

## Decision point (2026-12-13)

`ydk:req:translator/decision-point`. Sample: one 10-line verse, one rater, one run.

**Outcome: fail.** The rater would not play the verse to friends and would not sing it (user report).

- Lines: 10. Would play to friends: no.
- The verse was **not sung**, a departure from the rule's step 2. Singability, fun and line marks were not rated.
- Singable without edits: not measured. The harness prints 10 of 10 only because no line was marked (verified); that figure is not a result.
- Naturalness against "unnatural" marks: no comparison, because 0 lines were marked. Mean penalty over the 10 lines: 1.4565 (verified).
- Run pass share: 0.0760, at or above 0.05.

**Direction for step 3** (rule 5): the cloud translator may be used for personal use; the local translator continues as research only.
