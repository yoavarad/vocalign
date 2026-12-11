# Step 1 glossary

Locked terms for the step 1 spec. Song terms (line, phrase, slot, strength, section, rhyme group, kept text, voice, register, bend, pickup syllable, hard rule, stress clash, rhyme grade, locked line, flagged line, candidate, preset) are defined in [CONTEXT.md](../../CONTEXT.md) and are not repeated here. This list adds the terms step 1 introduces and names the synonyms not to use.

| Term | Meaning | DO NOT USE |
|---|---|---|
| **Song model** | The hand-editable song file [ydk:entity:song/Song] | song file format, chart, sheet |
| **Draft** | A file of Hebrew text per line id, to be scored [ydk:entity:scorer/Draft] | submission, attempt, input lines |
| **Sound tool** | The grapheme-to-phoneme program behind the seam [ydk:contract:phonology/SoundTool]; [ydk:lib:phonology/renikud] in step 1 | G2P model, nikud tool, vowelizer |
| **Phonology** | vocalign's own layer that turns a Hebrew line into forms, stress and rhyme sound [ydk:contract:phonology/Phonology] | phonetics module, analyzer |
| **Form** | One allowed syllabification of a word, with its stressed syllable [ydk:entity:phonology/WordForm] | variant, parse |
| **Spoken form** | A word's first form: how people commonly say it, shown to the singer | default form, canonical form, normative form |
| **Optional syllable** | A syllable a singer may sing or leave out (vocal shva, hataf vowel, final furtive patah) | elidable, silent syllable |
| **Prefix syllable** | An unstressed first syllable treated as a joined prefix such as *ve-* or *ha-*; neutral for stress [ydk:req:phonology/prefix-syllable] | clitic, particle |
| **Rhyme sound** | The parts of a word's spoken form that rhyme grading compares [ydk:entity:phonology/RhymeSound] | rhyme key, rime |
| **Pronunciation override** | A hand-written set of forms for a word, song-wide or for one line [ydk:entity:song/PronunciationOverride] | exception, lexicon entry, dictionary entry |
| **Could-not-read word** | A word the sound tool returned without a vowel or stress, or in a line whose word count did not match [ydk:req:phonology/unreadable-word] | unknown word, OOV, error word |
| **Alignment** | The placement of a line's syllables on its slots, with the bends used [ydk:entity:scorer/SlotAssignment] | mapping, fitting, layout |
| **Bend permission** | A bend the song model allows on a slot; an applied bend is one the chosen alignment uses [ydk:entity:scorer/AppliedBend] | bend flag (in prose), allowance |
| **Soft penalty** | The weighted cost of a line or group beyond the hard rules; lower is better | soft score (for the number), cost, loss |
| **Score report** | The scorer's output file [ydk:entity:scorer/ScoreReport] | results, evaluation, output |
| **Warning** | A problem the score report shows without failing a hard rule [ydk:entity:scorer/Warning] | flag (reserved for flagged line), notice, alert |
| **Rank key** | The four numbers that order lines from least to most bad [ydk:req:scorer/failure-order] | badness score, priority |
| **Hand check** | The user's own forms for the test set, written before seeing tool output [ydk:entity:phonology/HandCheckedLine] | gold labels, ground truth, annotations |
| **Accuracy test** | The 50-line measurement of a sound tool against the hand check [ydk:contract:phonology/AccuracyTest] | benchmark, eval |
| **Bar** | A pass threshold fixed before measuring, such as 95% for stress | target (for thresholds), goal |

Status words in line results: **pass**, **fail**, **unreadable**, **accepted locked**. Grades: **rich**, **plain**, **weak**, **none**. Strengths: **strong**, **normal**, **weak**.
