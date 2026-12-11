# ADR 0010: Optional-form rules v2: word-initial shva both ways, tighter guards

## Status
Accepted 2026-12-11 (user decisions on task #78, epic #76). Implemented in task #79; not yet measured (task #80). It replaces rule 2 of ydk:req:phonology/optional-syllables. Bars (ADR 0007) and the hand-check protocol (ADR 0009) stay unchanged.

## Context
On 2026-12-11 ReNikud passed syllables (95.2%) and stress (96.6%) on the 50-line set but failed the optional-set bar: of 115 words, 84 missed (docs/research/phonology.md). By kind:
- 50: the key listed a full and a shortened form that the rules do not produce. ReNikud often returns the colloquial form, and rule 2 can only drop a vowel, never add the full one back.
- 28: a rule added a form the key did not list.
- 6: variants with the same syllable count (gender readings, a stress variant).

That set is spent for the optional measure. This decision uses only the counts above and phonology principles. It uses no word from the set.

## Decision
Rules, detailed in docs/specs/hebrew-phonology.md, section "Optional-form rules v2 (accepted)":
1. **V1, word-initial shva both ways (adopted).** Keep the drop (*ne.sha.ma* also allows *nsha.ma*). Add a restore: a form that starts with two consonants also allows *e* between them (*zman* also allows *ze.man*). There is no restore on a word spelled with a geresh (or an apostrophe typed for one).
2. **V2, shared guards.** Neither direction applies when the two consonants are the same, when the second consonant is ʔ or h, or when the word's second letter is י or a single ו. The glottal and vowel-letter guards need a research check.
3. **V3, furtive patah.** Unchanged. Report its extra forms separately.
4. **V4, hataf.** No rule; hataf stays with overrides. The medial-guttural hataf rule V4a (*ach.rei* also allows *a.cha.rei*) is not adopted; revisit if the next run shows many hataf misses.
5. **V5, same-count variants.** No rule. They are handled by key guidance and overrides.

6. **Drop count.** `optional_dropped` is counted from the fullest form of the word, so a word costs the same whichever form ReNikud returned.
7. **Measure.** The single 95% exact-set bar of ADR 0007 stays. The accuracy report adds per-rule counts of missing and extra forms, without bars.

Next (task #79): update ydk:req:phonology/optional-syllables, implement V1, V2 and the drop count in `src/vocalign/phonology/forms.py` with unit tests on generic words, including a test that both tool answers give the same drop counts, then measure on a new 50-line set written and hand-checked before any tool output.

## Alternatives
- **Tune the rules on the spent set:** forbidden. A pass there would only show that the rules fit the set.
- **Drop all rules and use overrides only:** this gives exact sets only for words someone has overridden, and every word with a shva then needs hand work.
- **A model that outputs sung forms directly** (the user's later research direction): the long-term answer, but no such model exists yet. V1 and V2 are a cheap step until then.
- **Restore without guards:** this over-offers on loanwords and on full vowels, and the 28 extra-form misses show how costly extra forms are under the exact-set bar.

## Consequences
- Whichever form the tool returns, a word with an initial shva gets the same set. This may fix part of the 50-miss kind, the part where the tool returned the contracted form. The run does not split the 50 by cause, so the size of that part is unknown. It cannot fix medial hataf, which V4a would cover, or the 6 same-count variants.
- New risk: restore offers a wrong full form for loanwords without a geresh and for words with a silent initial shva (*shta.yim*). Overrides fix these. The next set must include such words so the risk is measured.
- V2's new guards (glottal, vowel letter) are argued from principle. The sources cited do not state them as rules, so a research check comes before coding.
- The accuracy report gains per-rule missing and extra counts, with no new bars. The key's guidance for the next set lists the full form of an initial shva as a sung form and gives one gender reading per word.
- Counting drops from the fullest form changes the meaning of the WordForm drop field (it was: syllables fewer than the spoken form) and the scorer tests that rely on it. #79 must cover this, with a test. `mark_prefix` must apply the spelling rule to a restored first syllable, and `optional_forms` must get the raw word for the geresh guard.
