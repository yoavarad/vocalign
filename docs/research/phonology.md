# Hebrew sound tool: Phonikud or ReNikud

Step 0 research, 2026-12-05; results added 2026-12-08 from the user's filled sheet `data/spikes/phonology/review.md`. **Status: the user decided on 2026-12-08: ReNikud, and the 95% bar for syllables and for stress. The optional-syllable bar is still a placeholder.**

**Decision:** ReNikud checks syllables and stress (see [Tool choice](#tool-choice)). **Accepted step 1 threshold:** at least 95% of words right for syllables and, separately, for stress. For optional syllables, at least 90% is a placeholder, not accepted and with no measurement behind it.

Claims are marked **verified** (read in the source or measured here) or **unverified**. A mark under a heading covers the whole section except where a claim is marked otherwise.

## Setup

**Verified** (measured or read on 2026-12-05; sizes, times and licenses not re-checked on 2026-12-08).

Both tools are released and ran locally on CPU (Windows 11, Python 3.12).

| | Phonikud | ReNikud |
|---|---|---|
| Packages | `phonikud` 0.4.1, `phonikud-onnx` 1.0.6 | `renikud-onnx` 0.1.1 |
| Source | [thewh1teagle/phonikud](https://github.com/thewh1teagle/phonikud) | [renikud/renikud](https://github.com/renikud/renikud) |
| Model | `Phonikud/phonikud-onnx`, `phonikud-1.0.int8.onnx` (revision `b806189`), plus the tokenizer of `dicta-il/dictabert-large-char-menaked` (`4dfc20b`) | `renikud/renikud`, `model.onnx` (`a59c632`) |
| Model download | 307.8 MB plus 18 KB tokenizer | 20.6 MB |
| License as stated by the project | CC BY 4.0 (README); the model page is tagged MIT. Tokenizer repo license not checked | CC BY 4.0 |
| Inference, 20 lines, one run | 11.7 s (about 0.6 s per line) | 1.3 s (about 0.07 s per line) |

Python packages shared by both take about 124 MB on disk (largest wheels: onnxruntime 15.9 MiB, numpy 12.0 MiB). The virtual environment with models is 443 MB. Run `spikes/phonology/try_tools.py` (see its header); it keeps model files inside the virtual environment.

## What each tool returns

**Verified** for the outputs of the calls the spike uses. That no other call or setting returns alternative forms is **unverified**.

| | Phonikud | ReNikud |
|---|---|---|
| Input | unvowelled Hebrew | unvowelled Hebrew |
| Vowelled Hebrew | yes, with extra marks for stress, vocal shva and prefixes | no |
| Phonemes (IPA) | yes | yes |
| Stress | one mark per word | one mark per word |
| Syllables | not returned | not returned |
| Alternative forms of a word | no | no |

Neither tool's pipeline returns syllables. The spike splits the phonemes itself, one syllable per vowel, the same way for both. So the syllable **count** comes from the tool's vowels; the boundary placement is ours.

## Optional syllables

**Verified** unless marked: the `phonemize` examples and the discarded `mark_vocal_shva` result were re-checked on 2026-12-08.

**Neither tool exposes optional syllables** as such: in the calls the spike uses, each gives exactly one pronunciation per word. Other calls or settings were not checked (**unverified**).

Phonikud gives material to derive them:

- **Vocal shva:** the model adds a meteg (U+05BD) to some letters. Removing it drops the vowel (`neʃamˈa` becomes `nʃamˈa`), so both forms can be generated. That these derived forms are the ones a singer would allow is **unverified**.
- **Hataf vowels:** visible as diacritics in the vowelled output.
- **Final furtive patah:** visible as a patah under a final ח, ע or הּ.

Limits seen so far:

- Deriving optional syllables from the meteg misses the vocal shva of an initial *ve-*. Phonikud pronounces a vav with a plain shva at the start of a word as `ve` without any meteg (`וְאֱמֶת` gives `veʔemˈet`, `וְלֹא` gives `velˈo`). The pronunciation is there; the mark is not. So review row 15.5 (ואמת) shows only "hataf" in the optional column.
- Phonikud 0.4.1 has rules for predicting vocal shva from spelling (`mark_vocal_shva`), but `phonemize` discards their result. On other letters the vowel then depends on a meteg from the model or typed by hand: `לְמִידָה` gives `lmidˈa` without it and `lemidˈa` with it.
- Dropping a hataf vowel is not a matter of removing a mark, and for words such as אני the dropped form is doubtful (**unverified**). The design counts hataf vowels as optional; this should be checked with the user.

ReNikud gives only phonemes. A vocal shva looks like any other `e`. A furtive patah could be guessed from the spelling (**unverified**); hataf vowels cannot be told apart.

## Test lines

**Verified.**

20 lines written for this test, in `data/spikes/phonology/lines.txt`: 5 everyday lyric, 3 slang, 3 names, 3 vocal shva, 3 hataf vowels, 3 final furtive patah. 108 words. They are unvowelled, as a translator would write them.

## Agreement and suspicions noted before review

The tools give the same syllables and stress on 94 of 108 words and differ on 14 (**verified**). Agreement is not accuracy.

The table is kept as written before the review. It holds the assistant's suspicions (**unverified**), not scores; the user's verdicts are in the next sections.

| Category | Word (review id) | Phonikud | ReNikud | Suspicion |
|---|---|---|---|---|
| Slang | סבבה (6.1) | `ˈsvba` | `sa.ˈba.ba` | Phonikud output has almost no vowels |
| Slang | וואלה (7.1) | `vu.ˈla` | `ˈwa.la` | Phonikud wrong |
| Slang | בלגן (7.4) | `bal.ˈɡan` | `ba.la.ˈɡan` | Phonikud drops a syllable |
| Slang | יאללה (6.3) | `ˈja.la` | `ˈjʔa.la.la` | ReNikud adds a syllable |
| Homograph | שרים, "sing" (14.3) | `ʃa.ˈʁim` | `sa.ˈʁim` | ReNikud reads "ministers" |
| Homograph | שר, "sings" (2.7) | `ˈsaʁ` | `ˈsaʁ` | both read "minister" |
| Ambiguous | פתח, לך (19.1, 1.3) | | | reading depends on tense or gender |
| Stress | ביחד, הבוקר (3.3, 3.6) | final | earlier | Phonikud wrong |
| Stress, names and loanwords | נועה, ואיתמר, אטומי (9.1, 9.2, 7.5) | | | tools differ; user decides |
| Formal or spoken form | ונדבר, הישנה, ויהונתן (3.4, 4.5, 10.3) | shorter or literary | spoken | depends on how the singer says it |
| Syllable count | בלעדייך (12.2) | `bil.ʔa.ˈda.jiχ` | `bil.ʔa.ˈdajχ` | tools differ by one syllable |

## Accuracy

**Verified** as a count of the user's verdicts, computed by script on 2026-12-08. The verdicts themselves are one person's judgment (see [Limits](#limits-of-these-results)).

| Tool | Syllables right | Stress right | Fully right |
|---|---|---|---|
| Phonikud | 101/108 (93.5%) | 103/108 (95.4%) | 97/108 (89.8%) |
| ReNikud | 107/108 (99.1%) | 106/108 (98.1%) | 103/108 (95.4%) |

How it was counted:

- A verdict of `+` makes both tools right. `P` or `R` makes the other tool wrong, with the winning tool's form as the reference. The user used only these three verdicts. One exception: row 2.7 is marked `+`, but the user confirmed on 2026-12-08 that it reads `ˈʃaʁ`, so it counts as wrong for both tools.
- **Syllables** are right when the number of syllables and their vowels match the reference (the hard rules use the count). Boundary placement is the spike's and is not charged.
- **Stress** is right when the same syllable is stressed, counted from the start or from the end of the word, so that an extra or missing syllable elsewhere is not charged twice.
- **Fully right** is the verdict itself (except row 2.7), so it also catches consonant errors. Two ReNikud errors (2.7, 14.3) are a consonant only. Counting them as syllable errors would give ReNikud 105/108 for syllables.

On the 14 words where the tools differ (**verified**):

| Tool | Syllables right | Stress right | Fully right |
|---|---|---|---|
| Phonikud | 7/14 | 9/14 | 4/14 |
| ReNikud | 13/14 | 12/14 | 10/14 |

On the other 94 words both tools were marked right in the sheet; one of them, 2.7, is wrong for both (consonant only).

By line category (**verified**; each category is only 3 or 5 lines):

| Category | Words | Phonikud syll. / stress / full | ReNikud syll. / stress / full |
|---|---|---|---|
| Everyday lyric | 30 | 28 / 28 / 25 | 30 / 30 / 29 |
| Slang | 16 | 13 / 14 / 13 | 15 / 15 / 14 |
| Names | 15 | 14 / 14 / 13 | 15 / 14 / 14 |
| Vocal shva | 16 | 15 / 16 / 15 | 16 / 16 / 15 |
| Hataf vowels | 15 | 15 / 15 / 15 | 15 / 15 / 15 |
| Final furtive patah | 16 | 16 / 16 / 16 | 16 / 16 / 16 |

The perfect scores on hataf and furtive patah words are for the single spoken form only, not for optional syllables.

## Failures by category

Every word the user's verdicts count against a tool. The verdicts are **verified** from the sheet (row 2.7 from the user's confirmation); the grouping by type of error is the assistant's.

Phonikud, 11 words:

| Type | Word (review id, line category) | Phonikud | Accepted | Wrong in |
|---|---|---|---|---|
| Slang word broken | סבבה (6.1, slang) | `ˈsvba` | `sa.ˈba.ba` | syllables, stress |
| Slang word broken | וואלה (7.1, slang) | `vu.ˈla` | `ˈwa.la` | syllables, stress, consonant |
| Slang word broken | בלגן (7.4, slang) | `bal.ˈɡan` | `ba.la.ˈɡan` | syllables |
| Literary or formal form | ונדבר (3.4, everyday) | `un.da.ˈbeʁ` | `ve.ne.da.ˈbeʁ` | syllables |
| Literary or formal form | הישנה (4.5, everyday) | `haj.ʃa.ˈna` | `ha.je.ʃa.ˈna` | syllables |
| Literary or formal form | ויהונתן (10.3, names) | `vi.ho.na.ˈtan` | `ve.je.ho.na.ˈtan` | syllables |
| Extra syllable in an ending | בלעדייך (12.2, vocal shva) | `bil.ʔa.ˈda.jiχ` | `bil.ʔa.ˈdajχ` | syllables |
| Stress put on the last syllable | ביחד (3.3, everyday) | `be.ja.ˈχad` | `be.ˈja.χad` | stress |
| Stress put on the last syllable | הבוקר (3.6, everyday) | `ha.bo.ˈkeʁ` | `ha.ˈbo.keʁ` | stress |
| Stress put on the last syllable (name) | ואיתמר (9.2, names) | `ve.ʔi.ta.ˈmaʁ` | `ve.ˈʔi.ta.maʁ` | stress |
| Homograph | שר (2.7, everyday) | `ˈsaʁ` | `ˈʃaʁ` | consonant only |

ReNikud, 5 words:

| Type | Word (review id, line category) | ReNikud | Accepted | Wrong in |
|---|---|---|---|---|
| Slang word broken | יאללה (6.3, slang) | `ˈjʔa.la.la` | `ˈja.la` | syllables, consonant |
| Stress (loanword) | אטומי (7.5, slang) | `ʔa.to.ˈmi` | `ʔa.ˈto.mi` | stress |
| Stress (name) | נועה (9.1, names) | `no.ˈʔa` | `ˈno.ʔa` | stress |
| Homograph | שרים (14.3, vocal shva) | `sa.ˈʁim` | `ʃa.ˈʁim` | consonant only |
| Homograph | שר (2.7, everyday) | `ˈsaʁ` | `ˈʃaʁ` | consonant only |

One word, שר (2.7), is wrong for both tools; the sheet marks it `+`.

## Limits of these results

- **Not blind:** the user saw both outputs side by side, with the tool names (**verified**). This may favor accepting a shown form, above all where the tools agree (**unverified**).
- **One reviewer**, no second opinion (**verified**).
- **Small and invented:** 20 lines, 108 words, written by the assistant for this test, not real lyrics. The tools differ in only 14 words (ReNikud alone right on 10, Phonikud alone on 4). An exact two-sided sign test on these gives p = 0.18 (all **verified**). The test treats words as independent (**unverified**), so the ranking is not settled.
- **Row 2.7 (שר)** is marked `+` although both tools give `ˈsaʁ` (**verified**). The user confirmed on 2026-12-08 that it reads `ˈʃaʁ` ("sings"). The counts here include it as wrong for both tools.
- **Optional syllables are unvalidated:** the user typed no parentheses. The sheet's optional column is Phonikud-derived and was not checked (one `+` typed there, row 2.3, was not counted) (**verified**).
- **Vowelled text was never reviewed:** the verdicts were on phoneme forms only. Phonikud's vowelled output for סבבה (6.1) is nearly unvowelled (**verified**).

## Tool choice

**Decided by the user, 2026-12-08: ReNikud** checks syllables and stress.

Why:

- Higher accuracy here: 6 more words than Phonikud right for syllables and 3 more for stress (**verified** on these 108 words). The gap is not statistically settled (see [Limits](#limits-of-these-results)).
- Model download about 15 times smaller and inference about 9 times faster (**verified**: measured 2026-12-05, times from one run).

Costs of this choice:

- No vowelled Hebrew (**verified**), which the lyrics sheet needs. How to get it is decided when the lyrics sheet is built. Phonikud is the candidate; its vowelled text was never reviewed (**verified**), and using it means two tools that may disagree on a word (they differ on 14 of 108 here, **verified**).
- No optional syllables, and no marks for vocal shva or hataf to derive them from (**verified** for the calls the spike uses). They need our own rules, which are untested.
- It still failed on 5 of 108 words: a slang word, stress in a loanword and a name, and two homographs (**verified**).

ReNikud's repository reports 89.3% word accuracy against 86.1% for Phonikud on its own 100-sentence benchmark ([docs/EVALUATION.md](https://github.com/renikud/renikud/blob/main/docs/EVALUATION.md)); this is self-reported, not on lyrics, and not reproduced here (**unverified**).

## Step 1 pass threshold

**The 95% bars for syllables and stress were accepted by the user on 2026-12-08.** The optional-syllable bar is a placeholder, to be fixed before the 50-line test is run. At the 5.4 words per line seen here, the test has about 270 words.

| Measure | Pass |
|---|---|
| Syllables (spoken form), per word | at least 95% |
| Stress, per word | at least 95% |
| Optional syllables: words where the allowed forms are exactly the user's | placeholder, not accepted: at least 90% of words that have an optional syllable in either the tool's or the user's answer |

Basis:

- The 95% figures were proposed as the assistant's judgment (**unverified**), not derived from any requirement, and accepted by the user.
- Arithmetic: with 5.4 words per line and independent errors (**unverified** assumption), 95% on one measure leaves about 76% of lines free of that error (0.95^5.4), and 95% on both leaves about 57% of lines free of both (0.95^10.8). A tool just passing can therefore still leave many lines with an error.
- On the 108 words here ReNikud measured 99.1% for syllables and 98.1% for stress, Phonikud 93.5% and 95.4% (**verified**). Passing the 50-line test is not assured for either (**unverified**).
- The optional-syllable figure is a placeholder with **no measurement behind it** (**unverified**); it was not accepted.
- Consonant and vowel-sound errors have no pass bar, but are counted and reported in the 50-line test, since rhyme depends on them. A vowel error also counts against syllables, as above.

Both tools are scored on the 50-line test.

For the test: use lines not seen here, closer to real lyrics; score each tool without hand pronunciation overrides; have the user mark optional syllables; and hide tool output from the reviewer, or at least have the reviewer write the forms first.

## Calling the tool: whole line or single word

Measured 2026-12-08 on CPU (`renikud-onnx` 0.1.1, model `a59c632`, onnxruntime 1.32.0). **Verified** means measured here. `spikes/phonology/word_vs_line.py` reproduces the line-against-word table; the other counts came from throwaway scripts that were not kept.

**A word's pronunciation depends on the text around it.** Raw outputs (**verified**):

| Input | ReNikud output |
|---|---|
| `שלום` | `ʃalˈom` |
| `שלום עולם` | `ʃlˈom ʔolˈam` |
| `שלום, עולם` | `ʃalˈom, ʔolˈam` |
| `עולם שלום` | `ʔolˈam ʃalˈom` |

- The cause is not the spike's syllable splitter: the vowel is already missing from the tool's raw output (**verified**).
- It is the model's prediction. It reads the whole input as characters; its probability of `a` after ש is 0.96 for the word alone and 0.35 before עולם (**verified**).
- `ʃlom ʔolam` is also a real Hebrew reading ("peace of the world", construct form), as is `ʃlom` in שלום בית, where the model gives it too. The user decided on 2026-12-08: the correct form here is `ʃalom ʔolam`, maybe not the most correct Hebrew but how people say it. So for this project `ʃlˈom ʔolˈam` counts as an error: the checker should follow spoken usage, and such lines need a pronunciation override. Phonikud gives the same two forms (**verified**).

### The 108 reviewed words

**Verified.** Each word alone (punctuation removed) against the same word in its line. The line outputs match the review sheet exactly.

- 9 words differ: syllable count 1, syllable count or vowels 5, stress 6, sounds 5 (one word can be in several).
- 7 of the 9 give a form alone that the user never saw, so it is unjudged. On the other 101 words, line and word alone score the same: syllables 101, stress 99, fully right 97 (one word each way: 7.5 is right only alone, 9.2 only in the line).

| Counted against the reviewed form, unjudged as wrong | Syllables | Stress | Fully right |
|---|---|---|---|
| Whole line | 107/108 | 106/108 | 103/108 |
| Word alone | 102/108 | 102/108 | 97/108 |

The "alone" row is a lower bound until the user judges these (**unverified** whether any is acceptable):

| id | word | In the line (accepted unless noted) | Alone, unjudged |
|---|---|---|---|
| 1.4 | בבית | `ba.ˈba.jit` | `ba.ˈba.jet` |
| 5.1 | את | `ˈʔat` | `ˈʔet` |
| 6.3 | יאללה | `ˈjʔa.la.la` (rejected; accepted `ˈja.la`) | `jʔa.la.ˈla` |
| 8.4 | חבל | `χa.ˈval` | `ˈχe.vel` |
| 11.4 | מתל | `mi.ˈtel` | `ma.ˈtal` |
| 12.1 | שמעי | `ʃim.ˈʔi` | `ʃimʔj` (as printed by the splitter: no stress, last vowel gone) |
| 20.1 | ירח | `ja.ˈʁe.aχ` | `ja.ʁe.ˈaχ` |

For comparison, Phonikud differs between line and word alone on 18 words (8 in syllable count), and matches the reviewed form on 97/108 in lines against 84/108 alone (**verified**). The context effect is not a reason to prefer Phonikud.

### Stability

**Verified.**

- Deterministic: the 20 lines gave identical output over 20 reruns, with one thread, and in 3 separate processes (this machine only; other hardware **unverified**).
- 94 distinct words, each in 8 frames (alone, first, middle, last, with and without commas and periods): 19 changed form, 8 of them in syllable count. A separate check of 13 words in 9 frames (adding a question mark): ספר gave four forms; מתל, חבל, שמעי and בבית three each; שלום, את, בוקר and ירח two each; אני, לך, שר and שרים one.
- While a line is typed word by word (each prefix of the 20 lines), 2 words changed form at some point: את and ירח.
- A newline is unknown to the model. All 20 lines sent as one text with newlines changed 27 of 108 words, many into non-words. Joined with spaces: 6; with `. `: 8.
- Punctuation changes output. Removing it from the 20 lines changed 2 words and scored 102/108 fully right instead of 103.
- Punctuation attached to a word can take its stress: `הבוקר!` gives `habokeʁ!`, with no stress mark. The package picks the stressed character from the whole space-separated token, punctuation included (read in its source). `…` did the same to one line-final word.
- Vowelled input is not supported: `שָׁלוֹם` gives `ʃeָׁloֹm`.

### Recommendation for the step 1 checker

The assistant's proposal (**unverified** on real lyrics). It does not change the choice of ReNikud: the evidence here does not argue against it for whole lines, which is what the review measured. It does show that **checking a word on its own is not covered by the accuracy figures above**.

1. Call `phonemize` once per lyric line, with that line only: no newlines, no neighboring lines.
2. Never call it on a single word to check a word. Split the line's output on spaces and take the word's position, checking that the word counts match.
3. After every edit, run the whole line again and update every word, not only the edited one. Treat results on an unfinished line as provisional.
4. Send ordinary punctuation as written. Remove vowel marks before the call.
5. If a word comes back with no stress mark or no vowel, show it as "could not read", not as pass or fail.
6. Score the 50-line test through this same call.

## Step 1 accuracy run: ReNikud on the 50-line set (2026-12-11)

Set: 50 new lines, 291 words. By category: everyday 13, slang 5, names 5, vocal shva 13, hataf 7, furtive patah 7. 87 words have more than one form in the answer key. Claude suggested the key without running any sound tool, and the user reviewed it before the run (ADR 0009). The run used no overrides and the same line call as scoring.

| Measure | Right / total | Percent | Bar | Result |
|---|---|---|---|---|
| Syllables (spoken form) | 277 / 291 | 95.19% | 95% | PASS |
| Stress | 281 / 291 | 96.56% | 95% | PASS |
| Optional-syllable sets | 31 / 115 | 26.96% | 95% | FAIL |

Sound errors (no bar): 31 words. Unreadable words: 0. Time per line on CPU: mean 0.036 s, P95 0.055 s.

The 84 optional-set misses break down as follows (counts only):
- 50: the key lists a full and a shortened form, often formal and colloquial, that the rules do not produce.
- 28: the rules added a form the key does not list.
- 6: other variants with the same syllable count, mostly readings that depend on gender or stress.

**Verdict (user decision, 2026-12-11).** The bars are not changed after the run.
- ReNikud is kept: it passes syllables and stress.
- The optional-syllable failure comes from vocalign's form rules, not from the sound tool, which returns one form per word. The Phonikud fallback (#42) would use the same rules, so it is closed as not addressing the failure.
- Next, the optional-form rules are reworked and then measured on a new 50-line set, written and hand-checked before any tool output. They are not tuned to this set, which is now spent for the optional measure.
- Until a rework passes, step 1 relies on overrides for optional forms.

**Later research direction (user note).** Build or train a better model that outputs a word's allowed sung forms directly, optional syllables included, instead of one form plus rules.
