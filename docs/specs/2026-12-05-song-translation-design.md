# vocalign: singable English-to-Hebrew song translation (design)

Status: approved 2026-12-05.
Items marked **(proposed)** were filled in by the assistant and can be overruled.
Terms such as line, phrase, slot and story are defined in `CONTEXT.md`.

## Intent

- Main goal: personal use. Translate songs on demand for friends and family and sing them for fun.
- Secondary goal: deepen academic research on singable song translation, possibly improving on published methods.

## Goals

- Input: an audio file plus the English lyrics as text.
- Output (phase A): Hebrew lyrics that can be sung on the original melody, as a lyrics sheet and a karaoke file.
- Priorities, in order:
  1. The melody stays the same to the ear. The Hebrew fits it, with only small bends: splitting a held note, merging repeated same-pitch notes, or adding or dropping a short pickup syllable.
  2. The song vibe stays the same: mood, rhyme, flow.
  3. Meaning stays as close as 1 and 2 allow, never below the story floor.
- Later: more selectable trade-off options (for example meaning-first).
- Phase B: synthetic Hebrew singing over the backing track.
- The translation method is pluggable: a cloud-LLM generate-and-check method must be easy to add.

## Non-goals

- Phase B work now.
- Imitating the original singer's voice.
- Audio without lyrics text (no lyric transcription).
- A hosted or public service.
- Our own karaoke player.
- Training or fine-tuning a model.

## Failure even if it technically works

- Lines have the right syllable count but cannot comfortably be sung.
- Hebrew reads as stiff, literal translation.
- Adding a second translation method requires changing the checker or the audio analysis.

## Constraints

- Machine: Windows 11, NVIDIA RTX 4050 Laptop GPU with 6 GB, Python 3.12.
- The first translation method runs locally.
- If the local model's Hebrew fails the user's singing test at the first decision point, a cloud LLM (approach 1) may be used. This sends lyrics to an outside service and costs money per song. Provider and spending cap are decided only then.
- Song audio and lyrics are copyrighted: they stay local and are never committed **(proposed)**. Two exceptions: the cloud fallback sends lyrics out, and songs that are verified free to share may be committed and published.
- 6 GB is tight: Dicta-LM 3.0 12B does not fit. Realistic candidates are Dicta-LM 3.0 1.7B and DictaLM 2.0 7B in 4-bit.

## Approaches

| Approach | For | Against |
|---|---|---|
| 1. Cloud LLM generates, our code checks and re-asks | Fastest route to good output | API cost per song, lyrics leave the machine |
| 2. Constrained writing on a local open Hebrew model | Free, repeatable, more research novelty | Harder to build; 6 GB limits model quality; unvowelled spelling hides syllables |
| 3. Fine-tune own model | Could learn Hebrew cover style | No dataset yet |

**Chosen: 2 first**, for easier building and testing, with infrastructure generic enough that 1 plugs in later.

## Translation rules

**Fit (hard rules)**
- Syllable count matches the slots after allowed bends. Optional Hebrew syllables (vocal shva, hataf vowels, a final furtive patah as in *ruach*) may be sung either way: any combination that fits passes without penalty, and the lyrics sheet shows the form to sing.
- No Hebrew word crosses a phrase boundary.
- Stress is judged per word. A word clashes when one of its unstressed syllables sits on a stronger slot than its stressed syllable. If that stronger slot is strong, the line fails; if it is normal, it is penalized. A one-syllable content word counts as stressed. One-syllable function words and prefixes (such as *ve-*, *ha-*) are neutral: they need no stress and cause no clash.
- Slot strength comes from the music (held longer, higher, on a main beat), with English word stress as backup. It can be overridden by hand.

**Rhyme**
- Graded rich, plain or weak; the preset decides what is acceptable. Sounds are compared, not letters.
- English rhyme groups are detected automatically from English sounds and are editable in the song model.
- Rhymes only within the English rhyme groups. A group may be dropped with a clear penalty and a flag; no new pattern is invented.
- Verses may drop different groups. Sections with identical English get identical Hebrew that fits every copy, using bends. A repeat with changed English is a separate section that shares rhyme preferences.

**Meaning**
- Per section the story survives: who does what, the feeling, no reversals. Images and details may be swapped, and meaning may move between lines within the section.
- A lost or reversed story is penalized heavily and flagged, never rejected automatically, because detection is unreliable. Suspect sections are shown with a back-translation. Candidate method: local Hebrew-to-English back-translation, then English contradiction detection plus meaning similarity (similarity alone misses negation).

**Settings per song, chosen before translating**
- Voice: singer and addressee gender (male, female, plural, no preference). Held across the song; a section may override. With no preference one choice is made and the assembler enforces it across the song.
- Register: modern everyday lyric (default), spoken/slangy, or poetic. Mixing is penalized. The first checkpoint tests only the default.
- Kept text: non-word singing and names stay as sung. The title hook is translated unless the user marks it to keep. Kept text fills slots and may anchor a rhyme. The lyrics sheet shows it in Hebrew letters with the English original.

**When rules cannot be met, or the user steps in**
- If no candidate passes, the tool spends extra effort on the line, then delivers the least bad one as a flagged line with the reason. Count and phrase boundaries weigh more than stress. Rules are never relaxed silently.
- The user may lock any line. A hand-written line is accepted even if it breaks hard rules (still reported). Translation works around locked lines, and hand-written lines are never credited to a method.

## Parts

Each part reads and writes plain files, so any part can be tested alone with hand-written input. **(proposed)**

1. **Song model** (shared data format). Sections, lines, phrases and slots. A slot is one English syllable holding a list of notes (pitch, onset, length), plus strength and the bends it allows; bends act on that note list, and hard rules count slots after bends. It also holds per-word pronunciation overrides. Each line has its English text, rhyme group, kept text and lock state. The song carries voice and register. Stored as JSON and hand-editable.
2. **Hebrew phonology.** Turns Hebrew text into syllables, stress position and rhyme sound. It returns every allowed syllabification of a word and honors pronunciation overrides. Tool: [ydk:lib:phonology/renikud], chosen after research; [ydk:lib:phonology/phonikud] and then pronunciation overrides are the fallback ([ADR 0006](../adrs/0006-renikud-sound-tool-with-fallback.md)).
3. **Scorer.** Given Hebrew lines and their targets, reports hard-rule results and soft scores: rhyme grade, story, naturalness, mood, register and voice consistency, and a penalty for each bend. Soft-score weights live in a named preset. The first preset is "song feel" (rhyme and flow above literal meaning). New options later are new presets.
4. **Translator interface.** Input: a whole section of target lines (including locked lines and kept text), voice, register, context, preset and optionally why earlier candidates failed. It writes whole-section drafts and returns ranked candidates per line, each tagged with its draft. It knows nothing about audio. The scorer is shared by all translators.
5. **Local translator** (first implementation), built in two steps **(proposed)**:
   - 5a: the local model writes many candidates and the scorer filters them;
   - 5b: syllable and stress limits applied during writing, checked at word boundaries and again on the finished line, with Hebrew phonology running on the CPU beside the model on the GPU.
   5a is the baseline that 5b must beat.
6. **Song assembler.** Picks one candidate per line so that rhyme groups agree, identical sections match, voice is consistent and locked lines are respected. Per-line retry and flagging work on the per-line candidate lists.
7. **Audio analysis.** Separates vocals from backing, aligns the given lyrics to the vocals, extracts pitches, finds phrases and slot strength, and writes a song model. Uses existing tools; choice follows a research step.
8. **Interface.** Command line. **(proposed)** Outputs:
   - lyrics sheet: vowelled Hebrew split into syllables with stress and bends marked, the English, a rough back-translation, and flags;
   - karaoke file that an existing player can highlight in time (format chosen in research; UltraStar, LRC and ASS subtitles with karaoke timing are candidates);
   - the backing track as an audio file.
9. **Ratings.** A simple editable file: bad lines marked with a reason, each section scored 1 to 5 for singability and fun, tied to the exact Hebrew sung and a rater nickname. Kept local.

## Build order

0. Research:
   - read the key papers and close the gaps listed in the related-work file;
   - compare Dicta-LM 3.0 1.7B with DictaLM 2.0 7B 4-bit, including speed with a per-word check during writing;
   - choose the Hebrew sound tool;
   - render one vowelled Hebrew line split into syllables in each candidate karaoke player to check right-to-left display, then choose the format;
   - throwaway test on one song: split vocals, align lyrics, measure median syllable onset error against a limit set before the test.
1. Song model, Hebrew phonology, scorer. The sound tool must first pass a test on about 50 hand-checked Hebrew lines (syllables, including optional ones, and stress); the pass bars are at least 95% of words right for syllables and for stress, and for optional-syllable sets ([ADR 0007](../adrs/0007-phonology-pass-bars.md)). Step 1 spec: [step1-overview.md](step1-overview.md).
2. Translator interface, local translator 5a, basic rhyme-aware picking and the ratings file, tested on one practice-song verse whose song model (slots, phrases, strengths) is written by hand. Log the share of candidates that pass the hard rules. Step 2 spec: [step2-overview.md](step2-overview.md).
   **Decision point:** the user sings the verse over the original or unaccompanied. Pass: for an 8-line verse, at least 6 lines are comfortably singable without edits (scale proportionally for other lengths) and the user would want to play it to friends. If it fails and fewer than 5% of candidates pass the hard rules, build 5b and sing again before blaming the model. If it fails again, or fails with 5% or more passing, approach 1 may be used for personal use; 5b then continues as research only and is no longer part of phase A.
3. Local translator 5b and the full song assembler.
4. Audio analysis.
5. Command line, lyrics sheet and karaoke file.

## What "done" means for phase A **(proposed)**

- It works on at least one practice song and one frozen song: one command takes audio plus lyrics and produces the lyrics sheet, karaoke file and backing track.
- Hand-fixing the song model takes at most 30 minutes per song and is logged.
- Every line either meets the hard rules or is flagged (hand-written locked lines are reported), and at most 15% of lines are flagged.
- The user can sing a verse and chorus over the backing track and judge it fun and natural.
- A dummy second translator, selected by configuration, passes an end-to-end test without changes to parts 1 to 3 or 6 to 9.

## Research track

- First question: on Hebrew, does constraining during writing (5b) beat generate-and-filter (5a), and later a cloud LLM (1)?
- Second: which automatic scores predict what people find singable and fun (leading to a formal metric for vibe), and an English-Hebrew singable translation benchmark once a literature search confirms the gap.
- Comparisons are fair: 5a and 5b get equal compute; a plain-prompt baseline (same model, told the syllable counts, no filter) is included; existing published Hebrew covers may serve as a human reference.
- Frozen songs are rated blind in shuffled order, each section marked as reviewed, and run only at named milestones. A second rater is sought. With five songs, results are indicative, not statistically significant.
- Ratings are collected from the first checkpoint. Until a formal metric exists, mood and naturalness are judged by ear; automatic scores for them are rough hints.
- Metrics recorded for every run: syllable-count distance, stress clash rate, rhyme grades, dropped rhymes, story score, bend count, candidate pass rate, flagged lines, run time.
- Test songs: about 3 practice songs (tuned on freely) and 5 frozen songs (never tuned on), of which 2 to 3 are free to share, with licenses checked for both lyrics and recording.
- Every run logs its inputs, settings, model and scores so it can be reproduced. A formal study design comes later.
- Related work is a first pass from search summaries; papers must be read before any claim of improvement.

## Further decisions **(proposed)**

- Everything in the first version runs locally (unless the cloud fallback is taken), including scoring and back-translation. Models may be loaded one at a time to fit 6 GB.
- Work per song: one command, then an optional edit loop (fix alignment, edit or lock lines, regenerate the rest). A run may take tens of minutes.
- Test songs are mid-tempo pop and ballads chosen by the user. Rap and internal rhyme are out of scope for now. No reference Hebrew translations are required.

## Left to the builder

Specific models and libraries (after research), file layout, exact JSON fields, scoring formulas and default weights, thresholds.

## Open risks

- A Hebrew model small enough for 6 GB may write weak lyrics.
- Vowel and stress prediction on lyrics (partial or poetic phrasing, slang) may be unreliable.
- Alignment on sung audio, and the phrases and strength derived from it, may be inaccurate; hand-editing the song model is the fallback.
- Strict stress on strong slots plus phrase boundaries may leave few passing candidates.
