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
   - a vocal shva at the start of a word may be dropped (*ne-sha-ma* also allows *nsha-ma*) or restored (*zman* also allows *ze-man*), under the guards of "Optional-form rules v2" below. Each form's drop count is counted from the word's fullest form.
   Hataf vowels get no rule in step 1: step 0 could not confirm that singers drop them (it questioned the dropped form of the word for "I"), and every extra form the user does not accept counts as a miss on the exact-set bar. A word whose hataf may be dropped gets that form from an override.
6. **Prefix syllables** [ydk:req:phonology/prefix-syllable]. Hebrew writes one-letter prefixes joined to the word, and the tool does not mark them. The prefix letters are exactly ו, ה, ב, כ, ל, מ and ש (as in *ve-*, *ha-*, *be-*, *ke-*, *le-*, *mi-*, *she-*). A spelling rule treats the first syllable as a neutral prefix when the word starts with one of these seven letters, the form has at least two syllables, and the first syllable is unstressed. When the rule is wrong it only misses a clash, never invents one; an override can set the answer.
7. **Rhyme sound.** From the spoken form: the sounds from the stressed vowel to the end, the consonants before that vowel, the vowel of the syllable before, whether the ending is an open vowel, and any grammatical ending such as the plural *-im*. The scorer grades rhymes from these [ydk:entity:phonology/RhymeSound].
8. **Unreadable words** [ydk:req:phonology/unreadable-word]. A word with no vowel or no stress mark after the retry is marked could-not-read. It is never guessed. An override makes it readable.

The result is one [ydk:entity:phonology/LineSounds] per line holding one [ydk:entity:phonology/WordSounds] per word, each with its forms [ydk:entity:phonology/WordForm] made of syllables [ydk:entity:phonology/Syllable]. A word has at most four forms from rules.

## Optional-form rules v2 (accepted)

**Status: accepted 2026-12-11 (user decisions, ADR 0010), implemented in task #79, not yet measured** (a new set, task #80). V2's two unsourced guards are still marked "needs research check".

**Why.** The 2026-12-11 run (docs/research/phonology.md) failed the optional-set bar: of 115 words in the population, 84 missed. 50 missed because the key listed a full and a shortened form that the rules do not produce, 28 because a rule added a form the key did not list, and 6 were variants with the same syllable count (gender readings, a stress variant). Syllables (95.2%) and stress (96.6%) passed, so the tool reads words well; the misses come from the rules. Only these counts are used here. No rule below is derived from a word of that set, which is spent for the optional measure; every example is a generic textbook word in transliteration.

**Main finding.** Rule 2 only removes a vowel. ReNikud often gives the colloquial form already (*zman*, not *ze.man*), and then no rule can add the full form back. A word-initial vocal shva is one optional vowel: whichever form the tool returns, the set should be the same {full, contracted} pair. Before v2 the result depended on which of the two the tool happened to return.

### Rules

**V1. Word-initial shva, both ways (replaces rule 2).**
- *Drop* (as rule 2 before v2): an unstressed first syllable of one consonant plus *e*, before a single consonant, gives the form without the *e* (*ne.sha.ma* also allows *nsha.ma*).
- *Restore* (new): a spoken form that starts with two consonants (an affricate counts as one) gives the form with *e* between them, in a syllable of its own and unstressed (*zman* also allows *ze.man*, *sfa.rim* also allows *se.fa.rim*, *bri.ut* also allows *be.ri.ut*).
- Rationale: in Modern Hebrew a word-initial shva is vocal by rule, and in speech its *e* is mostly dropped. Song lyrics use both: the full vowel when the melody gives the word an extra note, the cluster when it does not. So both forms are real sung forms, and neither should depend on which one the tool chose.
- Expected effect (hypothesis): may fix part of the "full and shortened form not produced" kind, the part where the tool gave the contracted form of an initial shva. The run does not split the 50 by cause (initial shva, medial hataf, other contractions), so the size of that part is unknown. Restore adds forms, so it can also add misses of the "rule added a form" kind (see risk). No effect on same-count variants.
- Drop count (accepted): `optional_dropped` is counted from the fullest form of the word in the set, not from the spoken form. So the same word always costs the same, whichever form ReNikud returned: the full form gets 0, the contracted form 1. This changed the meaning of the WordForm drop field (before: syllables fewer than the spoken form) and the scorer's search order, which now tries the fullest forms first. Task #79 tests that both tool answers give the same forms and counts.
- Prefix: `mark_prefix` marks a prefix only when a form's first syllable equals that of the fullest form (the first form with the most syllables), no longer the spoken form's. So a restored first syllable (*ze* in *ze.man*) takes the step 6 spelling rule, and a contracted first syllable is never marked, whichever form the tool returned. That keeps step 6's known limit: a root letter that looks like a prefix (the *b* of *be.ri.ut*) is marked wrongly, which only hides a clash.
- Over-offering risk: medium. Restore cannot tell a shva from an initial cluster that never had one. That covers loanwords (*plan*, *stu.dent*, *kri.za*) and the textbook exception *shta.yim* ("two"), whose shva is silent. Guard: no restore when the raw word has a geresh (׳ U+05F3) after a Hebrew letter, or an apostrophe ' or ’ typed in its place between two Hebrew letters, since it marks many loan sounds (an apostrophe after the last letter is taken as a closing quote). The normalized word has lost it (punctuation is stripped before the rules), so `optional_forms` must also receive the raw word. A loanword without a geresh still gets the wrong form, and an override fixes it.

**V2. Shared guards on the shva rule (restricts drop and restore).** Neither direction applies when:
- the two consonants are the same (today's guard, kept: dropping would make a doubled consonant);
- the second consonant is ʔ or h. Today's rule excludes these only as the first consonant. Assumption, unsourced: colloquial speech keeps the *e* before a glottal, since the glottal itself is often dropped. **Needs research check**;
- the word's second letter is י, or a single ו (not וו). Checked on the spelling alone, with no letter-to-sound alignment, unlike V4a. In unvowelled spelling these letters usually stand for a full vowel (tsere, hiriq, holam, shuruk), and a vocal shva is not written with one, so the *e* is probably not a shva. A doubled וו is a consonant *v* and does not trigger the guard. **Needs research check**.
- Rationale: a cluster is dropped or restored only where colloquial speech does it. ReNikud writes every *e* the same way, so a full *e* (tsere or segol) looks like a shva; the vowel-letter guard catches part of these from the spelling.
- Expected effect (hypothesis): may remove part of the "rule added a form the key did not list" kind, if some of those forms came from dropping an *e* that was not a shva. The run has no counts per rule, so this cannot be checked against it. The guards also limit V1's restore.
- Over-offering risk: lowers it. Under-offering risk: a real shva before a vowel letter loses its contracted form. *(Weakest rule: the sources cited do not state these guards, so a research check comes before coding. A voicing-pair guard was considered and dropped for lack of a source, since clusters such as *td* or *bd* are legal.)*

**V3. Furtive patah (rule 1): unchanged, measured on its own.** The merged form (*ru.ach* also allows *ruach*) is common in song and in speech. The run reports no count per rule, so it cannot say whether some of the 28 extra forms came from this rule. Keep it, and report extra forms per rule in the next run (see measure, below).

**V4. Hataf: no rule (accepted).** Hataf stays with overrides; revisit if the next run shows many hataf misses.
- A word-initial hataf (*cha.lom*, *ʔa.ni*, *ʔe.met*) stays without a rule. These vowels are kept in speech and in song, so dropping them over-offers, as step 0 already noted.
- Candidate V4a (not adopted, 2026-12-11): a guttural letter (ח, ע, א, ה) that closes a syllable in the middle of a word gives an extra form with a short echo of the vowel before it (*ach.rei* also allows *a.cha.rei*). Rationale: some patterns put a hataf after a guttural where colloquial speech closes the syllable (hataf patah is the usual one; other qualities depend on the pattern), and formal or careful singing keeps it. Risk: high. Whether the hataf appears depends on the word's pattern (*yach.dav* has none), and the phonemes do not show whether χ was spelled ח or כ. The rule would need letters aligned to sounds, which the step does not have. Without it, these words keep coming from overrides.
- Effect: the medial-hataf part of the first kind stays with overrides.

**V5. Same-count variants: no rule.** Gender readings are homographs. The line's context chooses one, so they belong to the spoken form (syllable and sound measures), not to optional forms. A stress variant does not change the syllable count. Rules cannot produce either, and adding them would over-offer. They stay overrides, and key guidance changes (below).

**Combination and order.** V1 and V3 each apply to the spoken form, and V1 also applies to V3's form, as rule 2 does today. Drop and restore never both fire on one form, because a form starts with either consonant plus *e* or with a cluster. So a word has at most four rule forms, as today. The spoken form comes first. The others are ordered by the absolute difference in syllable count from the spoken form, then V3 before V1, then V3 with V1. Drop and restore also skip a pair of consonants that could be read as one affricate (*t* and *s*), so each undoes the other. Overrides still replace all rules.

### The measure and the key's guidance

Decided 2026-12-11: the single 95% exact-set bar of ADR 0007 stays; no new bars. Bars and the test protocol may not change without a new ADR and a new hand-checked set. The spent set may not be re-scored under a new measure to claim a pass.

- **Keep the exact-set bar and also report its parts (accepted, report only).** Next to the exact-set percentage, report how many words miss a form the key lists and how many have a form the key does not list, each split by the rule that made the form. These are counts without bars and with no Hebrew. They show which rule to fix without re-reading words, and they would have answered V3.
- **Separate bars for missing and extra forms: not adopted.** Missing and extra forms keep costing the same under the one exact-set bar.
- **Make the key's guidance exact before the next set.** "List forms singers really use, not every formal reading" leaves open whether the full form of a word-initial shva counts. Decided: it is a sung form, since melodies often give that vowel its own note (V1 restore adopted), and the key lists it. The key should also give one gender reading per word, the one the line's context intends, and list a stress variant only if both stresses are common.
- **The next set** should cover loanwords with initial clusters and words with a vowel letter after the first consonant, so V1's and V2's risks are measured, not assumed.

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
