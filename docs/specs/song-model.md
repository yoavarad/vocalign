# Song model (design part 1)

Part of the step 1 spec; overview in [step1-overview.md](step1-overview.md). The design left the exact fields to the builder; the layout in the manifests is **(proposed)**.

## Purpose

The song model is the one file every part reads: the scorer now, translators in step 2, the assembler in step 3, and audio analysis writes it in step 4. In step 1 the user writes it by hand, so it must be readable and editable in a text editor, and loading must point at every mistake. Real song files hold English lyrics, so they live under data/ and are never committed; tests use invented fixtures with generic words.

## What a song holds

A song [ydk:entity:song/Song] has a title, a format version, a voice [ydk:entity:song/Voice] (singer and addressee gender), a register (everyday by default), its sections in sung order, and its pronunciation overrides.

A section [ydk:entity:song/Section] has an id, a display name, an optional voice override, and its lines in order. Sections with identical English are not marked in the file; matching them is the assembler's job in step 3.

A line [ydk:entity:song/Line] has an id that is unique in the song, so drafts and reports can name it; the English as printed; an optional rhyme group label; its slots; its kept text; and a lock state with the locked Hebrew. A rhyme group label is a capital letter or two, scoped to the section, and must be used by at least two lines of that section. Rhyme groups are typed by hand in step 1.

A slot [ydk:entity:song/Slot] is one English syllable. It holds the syllable's English text for the reader, the notes sung on it [ydk:entity:song/Note] (pitch, onset, length), a strength (strong, normal or weak), whether a phrase starts there, and the bends it allows.

## Phrases on slots

Lines and phrases are separate (ADR 0003), and a phrase may run on from one line into the next. The file therefore marks phrases on slots: a slot with a phrase start begins a new phrase, and the phrase runs until the next such slot anywhere in the song. The song's first slot must start a phrase. No separate phrase list exists, so lines and phrases cannot disagree.

## Bends

Each slot lists the bends allowed on it, chosen by whoever writes the file. The four kinds and their placement rules are in [ydk:req:song/bend-kinds]:

- a split lets one held note take two Hebrew syllables; the second is sung weak;
- a merge lets this slot and the next one, sung on the same pitch, take one syllable together;
- an added pickup lets one extra weak syllable come just before a phrase's first slot;
- a dropped pickup lets a weak slot at a phrase start stay empty.

The scorer uses only the permissions the file grants and charges a penalty for each one it uses. One alignment uses each permission at most once, and never uses two of split, merge and dropped pickup on the same slot.

## Kept text

Kept text [ydk:entity:song/KeptText] covers exactly three kinds: non-word singing (such as "oh" or "na na"), names, and words the user marks to keep (such as a title hook). Each entry has the English original, the Hebrew-letter spelling the Hebrew line must contain, and the slots it fills. In step 1 the scorer checks only that the Hebrew line contains it; it is read, counted and rhymed like any other Hebrew words.

## Locked lines

A line's lock state is none, a liked candidate fixed in place, or hand-written. A locked line carries its Hebrew in the song file, not in a draft. Hand-written locked lines are accepted even when they break a hard rule; the report still shows the results.

## Pronunciation overrides

A pronunciation override [ydk:entity:song/PronunciationOverride] gives the allowed forms of one written word, the spoken form first, in the same phoneme notation the sound tool uses, with dots between syllables and a stress mark before the stressed one. It can apply song-wide or to one line, and can say whether the word's first syllable is a neutral prefix. Matching and precedence follow [ydk:req:song/override-scope]: a line-scoped override beats a song-wide one, any override beats the tool, and an unused override only warns.

Overrides are how the user fixes what the tool reads wrongly: slang, names, homographs, and words whose reading changes next to another word. They also add hataf-vowel forms, which no rule produces in step 1 (see [hebrew-phonology.md](hebrew-phonology.md)).

## Drafts

A draft [ydk:entity:scorer/Draft] is a separate small file that maps line ids to Hebrew text. In step 1 the user writes it; from step 2 translators write it.

**Step 2 addition.** The song model format does not change in step 2. A translator reads a section through a request built from the song model [ydk:req:translator/section-request]; the translate command writes the delivered lines as a draft in this same format, so the score command can re-score it. The practice verse's song model is still written by hand under data/. Lines left out are not scored, and locked lines may not appear in it. A draft with no lines is valid: only the song's locked lines are scored.

## Loading and validation

The loader [ydk:contract:song/SongModelStore] reads a song file and a draft and returns them validated and read-only. It rejects a song file that breaks any rule of [ydk:req:song/model-validity]: wrong structure or values, unknown fields (so that a typo is caught rather than ignored), duplicate ids, a first slot without a phrase start, a rhyme group with one line, a lock without its Hebrew, kept text outside its line, misplaced bend permissions, or conflicting overrides. It reports every problem at once, each with its location in the file, through [ydk:exception:song/SongModelInvalid]. A draft with an unknown or locked line id, empty text, a newline, or letters from another script fails with [ydk:exception:scorer/DraftInvalid]. A missing or non-UTF-8 file fails with [ydk:exception:cli/InputFileUnreadable].

## Example of hand-editing

To fix a line the tool reads wrongly, the user opens the song file, adds an override for the word with the form they say, and runs the score command again. To let a held note carry two Hebrew syllables, they add a split permission on that slot. To tell the scorer a breath falls inside a line, they set a phrase start on the slot after the breath. Each change is one value in one place.

## Tests

[ydk:test:song/loader.unit] covers valid fixtures, the full problem list, unknown fields, lock consistency, override conflicts, draft checks and file encoding.
