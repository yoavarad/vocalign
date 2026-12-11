# Hebrew phonology (design part 2)

Part of the step 1 spec; overview in [step1-overview.md](step1-overview.md). Facts about the tools come from step 0 research in [docs/research/phonology.md](../research/phonology.md).

## Purpose

Translators write Hebrew without vowel marks, which hides how many syllables a word has and where its stress falls. Phonology [ydk:contract:phonology/Phonology] turns a Hebrew line into, per word: every allowed syllabification (the spoken form first), the stressed syllable, which syllable is a neutral prefix, and the rhyme sound. The scorer depends on nothing else about Hebrew.

## The sound tool

The user chose [ydk:lib:phonology/renikud] on 2026-12-08 (ADR 0006). It reads unvowelled Hebrew and returns phonemes with one stress mark per word. It returns no syllables, no optional forms and no prefix marks, so vocalign adds those by rule. It runs on the CPU, about 0.07 s per line in step 0, so it can later run beside a translator on the GPU [ydk:nfr:phonology/cpu-latency].

The tool sits behind a seam [ydk:contract:phonology/SoundTool] with one call: raw output for one line. The seam exists for two real users: unit tests, which replace the tool with a stub returning hand-written phoneme strings, and the fallback to Phonikud [ydk:lib:phonology/phonikud], built only if the chosen tool fails a bar [ydk:req:phonology/tool-fallback].

## Analysing a line

The steps for one line, in order:

1. **Normalize.** Remove vowel and cantillation marks, turn maqaf into a space, collapse spaces, drop tokens with no Hebrew letter. Punctuation attached to a word stays, because step 0 found that removing it changes the tool's reading.
2. **One call per line** [ydk:req:phonology/line-call]. The tool's reading of a word depends on its neighbours, a newline corrupts its output, and its accuracy was measured on whole lines. So the whole line goes in once, never a word alone and never with other lines. The output is split on spaces and matched to the input words by position; a different count makes every word of the line unreadable. If punctuation attached to a word swallowed its stress mark, the line is sent once more with that punctuation removed, and only that word takes the second answer.
3. **Overrides first** [ydk:req:song/override-scope]. A word with a matching pronunciation override takes the override's forms as given; the tool's answer and the rules below are not used for it.
4. **Syllables** [ydk:req:phonology/syllable-split]. One syllable per vowel. A single consonant between vowels starts the next syllable; of two or more, the first closes the previous syllable. The affricates ts, tʃ and dʒ count as one consonant. The stressed syllable is the one whose vowel follows the stress mark.
5. **Optional syllables** [ydk:req:phonology/optional-syllables]. The tool gives one form per word, so rules add the forms a singer may also use:
   - a final furtive patah (a word spelled ending in ח or ע, sounding like *ya-re-ach*) may merge into the syllable before it;
   - a vocal shva at the start of a word (an unstressed consonant plus e before a single consonant, as in *ne-sha-ma*) may be dropped.
   Hataf vowels get no rule in step 1: step 0 could not confirm that singers drop them (it questioned the dropped form of the word for "I"), and every extra form the user does not accept counts as a miss on the exact-set bar. A word whose hataf may be dropped gets that form from an override.
6. **Prefix syllables** [ydk:req:phonology/prefix-syllable]. Hebrew writes one-letter prefixes joined to the word, and the tool does not mark them. The prefix letters are exactly ו, ה, ב, כ, ל, מ and ש (as in *ve-*, *ha-*, *be-*, *ke-*, *le-*, *mi-*, *she-*). A spelling rule treats the first syllable as a neutral prefix when the word starts with one of these seven letters, the form has at least two syllables, and the first syllable is unstressed. When the rule is wrong it only misses a clash, never invents one; an override can set the answer.
7. **Rhyme sound.** From the spoken form: the sounds from the stressed vowel to the end, the consonants before that vowel, the vowel of the syllable before, whether the ending is an open vowel, and any grammatical ending such as the plural *-im*. The scorer grades rhymes from these [ydk:entity:phonology/RhymeSound].
8. **Unreadable words** [ydk:req:phonology/unreadable-word]. A word with no vowel or no stress mark after the retry is marked could-not-read. It is never guessed. An override makes it readable.

The result is one [ydk:entity:phonology/LineSounds] per line holding one [ydk:entity:phonology/WordSounds] per word, each with its forms [ydk:entity:phonology/WordForm] made of syllables [ydk:entity:phonology/Syllable]. A word has at most four forms from rules.

## Pronunciation follows spoken usage

Forms describe how people commonly say a word, not strict normative grammar (user decision, 2026-12-08). Where the tool reads a word in a context-dependent or formal way that differs from common speech, the spoken reading is right and the user adds an override. Step 0's example: two common words said together, where the tool shortens the first, but people say it in full.

## The 50-line accuracy test

Before step 1 is done, the tool must pass three bars on a new hand-checked set of 50 lines and at least 250 words (ADR 0007):

| Measure | Bar |
|---|---|
| Spoken-form syllables right (count and vowels) | at least 95% [ydk:nfr:phonology/syllable-accuracy] |
| Stress right (same syllable, counted from the start or the end) | at least 95% [ydk:nfr:phonology/stress-accuracy] |
| Optional-syllable set right (exactly the user's set of forms) | at least 95% [ydk:nfr:phonology/optional-accuracy] |

The optional measure counts only words that have more than one form in the tool's or the user's answer **(proposed)**, so that the many words with one form cannot hide misses. Consonant and vowel-sound differences are counted and reported without a bar, since rhyme depends on them.

How the test is made and run [ydk:req:phonology/hand-check-protocol]:

1. The assistant drafts 50 new lyric-style lines with generic words, none from step 0 and none copied from a song, covering everyday lyric, slang, names and loanwords, vocal shva, hataf vowels and furtive patah. The user approves them. The set must reach the sizes in [ydk:nfr:phonology/test-set-size]: 50 lines, at least 250 words, at least 30 words with an optional syllable.
2. Every word's allowed forms, spoken form first, are fixed before any tool output is seen: Claude suggests them from the lines and these rules without running a sound tool, and the user reviews and corrects them (ADR 0009). Each line is one [ydk:entity:phonology/HandCheckedLine]. The file stays under data/.
3. The user runs [ydk:cli:vocalign/phonology-test], which checks the set and refuses one that is too small or malformed [ydk:exception:phonology/TestSetInvalid], then analyses each line through the same line call as scoring, without overrides [ydk:contract:phonology/AccuracyTest].
4. The command writes an accuracy report [ydk:entity:phonology/AccuracyReport] with counts, percentages, pass flags and the positions of missed words, and no Hebrew text, so it can be summarised in docs/research/phonology.md.
5. If any bar fails, the fallback runs [ydk:req:phonology/tool-fallback]: the same test on Phonikud; if both fail, the tool with more bars passed is kept (ties: higher mean percentage), step 1 relies on overrides, and the miss rates are logged. The comparison reports a sign test on the words where the tools differ, or says the sample is too small. The bars are fixed before the run and never changed after it.

## Failure cases

- Tool package or model file missing, or the tool raising during a call: [ydk:exception:phonology/PhonologyUnavailable], exit code 3, with the setup step. No GPU is involved, so a missing GPU is never the cause.
- Tool output with the wrong word count, or a word with no vowel or stress: that line's words are could-not-read; the run goes on.
- A word read wrongly but readably: invisible to phonology; the user fixes it with an override after reading the report.

## Tests

- [ydk:test:phonology/analysis.unit]: every rule above on a stub tool with hand-written phoneme strings.
- [ydk:test:phonology/accuracy.unit]: the counting rules of the accuracy test on tiny invented fixtures.
- [ydk:test:phonology/renikud.integration]: the real tool on the CPU, reproducing step 0 measurements on generic words, and the timing bar.
