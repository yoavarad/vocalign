# Scorer (design part 3)

Part of the step 1 spec; overview in [step1-overview.md](step1-overview.md).

## Purpose

The scorer [ydk:contract:scorer/Scorer] answers, for Hebrew lines and their song model, whether each line fits the melody and how much it costs in feel. Every translator shares it (ADR 0001), so it takes only a song model, Hebrew text and a preset, and knows nothing about who wrote the Hebrew.

In step 1 the scorer is rules-only (ADR 0005): the three hard rules, the rhyme grade, dropped rhymes and bend penalties. Story, naturalness and mood need language models, and voice and register checks need Hebrew grammar the rules cannot read from unvowelled text; all five were planned for step 2. **Step 2 amendment:** step 2 fills story and naturalness; voice and register move to step 3 and mood to a later step. Their places already exist in every line result, marked not scored [ydk:req:scorer/deferred-soft-scores], so step 2 fills them without changing the report's layout.

**Step 2 addition** (ADR 0011). Step 2 fills two of the five places, story and naturalness; mood, voice and register stay not scored until later steps. The scorer takes an optional soft scorer [ydk:contract:softscore/SoftScorer] and stays independent of any translator. Without one, its output is exactly as described here. With one, only the values of the story and naturalness keys change, from not scored to a number; no field, key, warning kind or enum value is added [ydk:req:softscore/report-fill]. Naturalness is filled per line; story is judged per section and each of the section's lines carries an equal share, so the report total counts it once. The rules are in [translator.md](translator.md).

## Scoring a line

The scorer asks phonology for the line's word forms, then searches for the best way to sing the syllables on the slots.

**Fit: syllable count** [ydk:req:scorer/syllable-count]. One form is chosen per word. Combinations that drop the fewest optional syllables are tried first, counted from each word's fullest form so that a word costs the same whichever form the sound tool returned (ADR 0010), up to the preset's limit of 256; reaching the limit adds a search-truncated warning, and if no tried combination fits, the line fails like any other count failure. The user then pins the word's forms with a pronunciation override, which removes combinations. For each combination, an alignment places the syllables on the slots in order: one per slot, two on a split slot, one on a merged pair, none on a dropped pickup, and one extra weak syllable for an added pickup. The rule passes when some combination fills every slot exactly. Optional syllables cost nothing: any combination that fits passes. When none fits, the report gives the signed difference between the Hebrew syllable count and the nearest count the bends allow, and the next two rules are not evaluated.

**Choosing the alignment.** Among all fitting alignments the scorer keeps the one with, in order, the fewest words crossing a phrase boundary, the fewest stress clashes on strong slots, the lowest soft penalty, the fewest dropped optional syllables, and the earliest bends. Each placed syllable is a [ydk:entity:scorer/SlotAssignment] and each used bend an [ydk:entity:scorer/AppliedBend].

**Fit: phrase boundaries** [ydk:req:scorer/phrase-boundary]. A boundary lies before every slot inside the line that starts a phrase. A word with syllables on both sides of a boundary fails the line. An added pickup belongs to the phrase it leads into.

**Fit: stress** [ydk:req:scorer/stress-clash]. Judged per word on the chosen alignment. An unstressed syllable sung on a stronger slot than the word's stressed syllable is a clash [ydk:entity:scorer/StressClash]: on a strong slot the line fails; on a normal slot it costs a penalty. A one-syllable word cannot clash, and neutral prefix syllables are ignored. A split's second syllable is sung weak, a merged pair takes the stronger strength of its two slots, and an added pickup is weak.

**Bends** [ydk:req:scorer/bend-penalty]. Every bend used costs its preset penalty and is listed, so the singer sees it.

**Locked lines** [ydk:req:scorer/locked-lines]. Their Hebrew comes from the song file. They are scored and rhymed like other lines. A hand-written locked line that breaks a hard rule is reported as accepted, with its failures shown; a locked candidate that breaks one fails.

**Kept text** [ydk:req:scorer/kept-text]. If the line does not contain its kept text, a warning says so. Whether kept text sits on its own slots is checked from step 3 (**Step 2 amendment**; was step 2).

**Unreadable lines.** A line with a word phonology could not read is reported as unreadable, with no hard-rule verdict and a warning naming the word [ydk:req:phonology/unreadable-word].

The line's result is a [ydk:entity:scorer/LineScore] with its status (pass, fail, unreadable or accepted locked), the three rule results, the alignment, bends, clashes, forms used, soft penalties and warnings [ydk:entity:scorer/Warning].

## Least-bad order

When no candidate passes, a later part delivers the least bad one and flags it. The scorer gives each line a rank key for that [ydk:req:scorer/failure-order]: first the size of the syllable count miss, then words crossing a phrase boundary, then strong clashes, then soft penalty. Count and phrase boundaries thus weigh more than stress, as the design requires. Unreadable lines sort last.

## Rhyme

**Grades** [ydk:req:scorer/rhyme-grade]. Two line endings are compared by sound, from the rhyme sounds phonology gives for each line's last word, never by letters:

- **plain**: the sounds match from the last stressed vowel to the end; when that is only an open vowel, the consonant before it must match too;
- **rich**: plain, and the match reaches one step further back (the consonant before a closed ending, or the vowel before an open one);
- **weak**: only a shared grammatical ending, such as the plural *-im* or the past *-nu*, matches;
- **none**: anything else.

Rich rhymes that pair different parts of speech need a tagger and are recognised from step 3 (**Step 2 amendment**; was step 2).

**Groups** [ydk:req:scorer/dropped-rhyme]. The scorer grades only the English rhyme groups of the song model and never invents a pattern. A group with at least two scored lines gets a grade for every pair of lines, and its grade is the lowest pair. A group with fewer than two scored lines, after leaving out lines absent from the draft and unreadable lines, gets no grade, no penalty and no group result. Below the preset's minimum, the group is dropped: it costs the preset's penalty and gets a warning, but no line fails because of it. Unreadable lines are left out of their group with a warning. Each group's result is a [ydk:entity:scorer/RhymeGroupScore].

## Preset "song feel"

Soft-score weights live in a named preset [ydk:entity:scorer/Preset]. Step 1 ships one, "song feel", which puts rhyme and flow above literal meaning **(proposed numbers)**:

| Item | Penalty |
|---|---|
| Rhyme group graded rich / plain / weak / none | 0 / 0.5 / 3 / 6 |
| Lowest grade that keeps a group | plain |
| Bend: split / merge / added pickup / dropped pickup | 1 / 1 / 1.5 / 1.5 |
| Stress clash on a normal slot | 2 |
| Most word-form combinations tried per line | 256 |

Lower total penalty is better. Step 2 adds weights for the model-based scores and tunes these numbers against ratings.

**Step 2 addition.** The preset gains a story weight, a story floor penalty, a contradiction limit, a similarity floor and a naturalness weight, all **(proposed)**; values and reasons are in [translator.md](translator.md). The numbers above are unchanged in step 2. New trade-off options later are new presets. An unknown preset name stops the run with [ydk:exception:scorer/PresetInvalid].

## The report

Scoring a whole draft [ydk:entity:scorer/Draft] gives one [ydk:entity:scorer/ScoreReport]: the song title, preset and tool, one result per scored line in song order, one result per graded rhyme group, the total soft penalty, line counts per status, and the report-level warnings. Report-level warnings are exactly three kinds: unused override, dropped rhyme and rhyme line unreadable. Line-level warnings are exactly three kinds: could-not-read word, missing kept text and search truncated. The report has no timestamps, so the same inputs give the same file.

## Speed

Step 2 will score many candidates per line, so a typical line (up to 20 slots, up to 16 form combinations) must score in at most 100 ms at P95 without phonology time, and the worst case (256 combinations) within 2 s [ydk:nfr:scorer/line-latency]. The target is timed on a line granting a realistic handful of bends (six), not every legal bend: the number of fitting alignments grows exponentially with bends that cancel each other out, so the best alignment is found with a search that weighs the choice rules as it goes, not by listing every fit.

## Tests

- [ydk:test:scorer/hard-rules.unit]: every acceptance criterion of the alignment, phrase, stress, bend, locked-line, kept-text, unreadable and deferred-score rules, on hand-written song fixtures with a stub phonology, plus the timing check.
- [ydk:test:scorer/rhyme.unit]: grade examples for each grade and group scoring.
