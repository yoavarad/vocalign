# vocalign

Translating English songs into Hebrew lyrics that can be sung on the original melody.

## Language

**Line**:
One line of the lyrics as printed. It is the unit that carries meaning and rhyme.
_Avoid_: verse (for a single line), row

**Phrase**:
An unbroken sung run between pauses. A Hebrew word never crosses a phrase boundary. Phrases and lines need not coincide.
_Avoid_: breath, segment

**Slot**:
The place of one English syllable in the melody, with the note or notes sung on it. Without bends it takes exactly one Hebrew syllable.
_Avoid_: note, beat, position

**Song model**:
The description of one song's lines, phrases and slots that translation works from.

**Strength**:
How much a slot demands stress: **strong**, **normal** or **weak**.
_Avoid_: accent, weight

**Stress clash**:
A word with an unstressed syllable on a stronger slot than its stressed syllable. On a strong slot it breaks a hard rule; on a normal slot it is penalized.

**Section**:
A named part of a song, such as a verse or chorus. Sections with identical English get identical Hebrew.
_Avoid_: stanza, block

**Rhyme group**:
The lines of a section that rhyme with each other in the English. Hebrew rhymes only within these groups; a group may be dropped, never replaced by a new pattern.

**Dropped rhyme**:
A rhyme group the Hebrew gives up. It is penalized and shown to the singer.

**Kept text**:
Words that stay as sung in the English: non-word singing such as "oh" or "na na", names, and anything the user marks to keep. Kept text still fills slots and may anchor a rhyme.
_Avoid_: untranslated words, skip list

**Voice**:
Who is singing to whom: the singer's grammatical gender and the addressee's (male, female, plural, or no preference). Set once per song before translating and held throughout; a section may override it.
_Avoid_: speaker, persona

**Story**:
What a section's meaning must preserve: who does what, the feeling, and no reversals. Images and details may be swapped.
_Avoid_: gist, semantics

**Register**:
The style of Hebrew for a whole song: modern everyday lyric (default), spoken/slangy, or poetic. Chosen before translating; mixing is penalized.
_Avoid_: tone, style

**Bend**:
A small allowed departure from the melody's syllable layout: splitting a held note, merging repeated same-pitch notes, or adding or dropping a pickup syllable. Penalized and shown to the singer.

**Pickup syllable**:
A short syllable sung just before the first main beat of a phrase.

**Lyrics sheet**:
The static, readable output a singer follows.

**Back-translation**:
The Hebrew rendered back into English, to check meaning.

**Karaoke file**:
The timed output that lets an existing karaoke player highlight Hebrew syllables as the song plays.

**Hard rule**:
A requirement a Hebrew line must meet to count as fitting the melody: syllable count matching the slots after bends, no word crossing a phrase boundary, and no stress clash on a strong slot.

**Flagged line**:
A line delivered even though it breaks a hard rule, because no candidate passed. It states why it fails.
_Avoid_: failed line, error

**Rating**:
A person's judgment after singing a translation: bad lines with reasons, and section scores for singability and fun.
_Avoid_: feedback, review

**Practice song**:
A test song the methods may be tuned on.

**Frozen song**:
A test song never used for tuning, scored only to compare methods.
_Avoid_: held-out set, benchmark song

**Locked line**:
A line the user fixes in place, either hand-written or a liked candidate. A hand-written one is accepted even if it breaks hard rules, which are still reported. Translation works around locked lines, and hand-written ones are never credited to a method.
_Avoid_: override, pinned line

**Rhyme grade**:
The quality of a rhyme between two line endings. **Plain**: sounds match from the last stressed vowel to the end; when that is only an open final vowel (as in *li* / *ani*), the consonant before it must match too. **Rich**: a plain rhyme whose match reaches further back, or that pairs different parts of speech. **Weak**: only a shared grammatical ending matches.

**Candidate**:
One proposed Hebrew line, not yet chosen.

**Preset**:
A named choice of how trade-offs between rhyme, flow and meaning are weighed.

**Decision point**:
The checkpoint where the user sings an early translation and decides how to continue.
