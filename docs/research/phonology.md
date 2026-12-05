# Hebrew sound tool: Phonikud or ReNikud

Step 0 research, 2026-12-05. **Status: waiting for the user's review.** Accuracy, the failure list, the tool choice and the step 1 threshold are pending until `data/spikes/phonology/review.md` is filled in.

## Setup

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

**Neither tool exposes optional syllables** as such: each gives exactly one pronunciation.

Phonikud gives material to derive them:

- **Vocal shva:** the model adds a meteg (U+05BD) to some letters. Removing it drops the vowel (`neʃamˈa` becomes `nʃamˈa`), so both forms can be generated.
- **Hataf vowels:** visible as diacritics in the vowelled output.
- **Final furtive patah:** visible as a patah under a final ח, ע or הּ.

Limits seen so far:

- Deriving optional syllables from the meteg misses the vocal shva of an initial *ve-*. Phonikud pronounces a vav with a plain shva at the start of a word as `ve` without any meteg (`וְאֱמֶת` gives `veʔemˈet`, `וְלֹא` gives `velˈo`). The pronunciation is there; the mark is not. So review row 15.5 (ואמת) shows only "hataf" in the optional column.
- Phonikud 0.4.1 has rules for predicting vocal shva from spelling (`mark_vocal_shva`), but `phonemize` discards their result. On other letters the vowel then depends on a meteg from the model or typed by hand: `לְמִידָה` gives `lmidˈa` without it and `lemidˈa` with it.
- Dropping a hataf vowel is not a matter of removing a mark, and for words such as אני the dropped form is doubtful. The design counts hataf vowels as optional; this should be checked with the user.

ReNikud gives only phonemes. A vocal shva looks like any other `e`. A furtive patah could be guessed from the spelling; hataf vowels cannot be told apart.

## Test lines

20 lines written for this test, in `data/spikes/phonology/lines.txt`: 5 everyday lyric, 3 slang, 3 names, 3 vocal shva, 3 hataf vowels, 3 final furtive patah. 108 words. They are unvowelled, as a translator would write them.

## Results before review

The tools give the same syllables and stress on 94 of 108 words and differ on 14. Agreement is not accuracy.

The following are the assistant's **unconfirmed suspicions**, listed to guide attention. They are not scores.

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

Pending user review.

| Tool | Word accuracy, syllables | Word accuracy, stress |
|---|---|---|
| Phonikud | pending | pending |
| ReNikud | pending | pending |

How it will be counted: per word, over all 108 words. Syllables are right when the count and sounds match the user's form (the count matters most, since the hard rules use it); a boundary error caused by the spike's splitting is not charged to the tool. Stress is right when the stressed syllable matches.

## Failures by category

Pending user review.

## Tool choice

Pending user review. Points that do not depend on accuracy:

- The lyrics sheet needs vowelled Hebrew and the checker needs optional syllables. Only Phonikud helps with either.
- ReNikud is about 15 times smaller and was about 9 times faster here, which matters for checking during writing (step 5b).
- Using both (for example Phonikud for vowelling and ReNikud as a second opinion where they differ) is possible, but not evaluated.
- ReNikud's repository reports 89.3% word accuracy against 86.1% for Phonikud on its own 100-sentence benchmark ([docs/EVALUATION.md](https://github.com/renikud/renikud/blob/main/docs/EVALUATION.md)). This is self-reported, not on lyrics, and not reproduced here.

## Step 1 pass threshold

Pending user review. To be proposed for the 50-line test from the measured accuracy, separately for syllables and stress, including optional syllables.
