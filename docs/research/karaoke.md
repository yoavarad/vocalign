# Karaoke format choice (step 0, task 4)

Date: 2026-12-05, updated 2026-12-08. Status: **choice accepted** (ASS in mpv). The other two
players were not tested.
"Verified" means checked in a cited spec, source file or script run. It does not mean seen in a
player; display results are marked separately.

## Recommendation (accepted 2026-12-08)

**ASS with `\k` tags and `Encoding: -1`, played in mpv.** Frames rendered by mpv showed correct
right-to-left order, nikud and highlight (see results), and the user accepted it ("looks great").

- UltraStar `.txt` is likely unusable for Hebrew in UltraStar Deluxe (source reading, untested).
- Enhanced LRC was not tested (unknown).

## Samples

Made by `python spikes/karaoke/make_samples.py` into `data/spikes/karaoke/`:
`sample.txt` (UltraStar), `sample.lrc`, `sample.ass`, `sample.wav` (10 s of silence).

Invented line, 8 syllables, 4 words: הַשֶּׁמֶשׁ עוֹלָה עַל הַיָּם (the sun rises over the sea).
Syllables: הַ · שֶּׁ · מֶשׁ | עוֹ · לָה | עַל | הַ · יָּם.
Syllable starts (s): 2.0, 2.5, 3.3, 3.9, 4.4, 5.4, 5.9, 6.4; the last ends at 8.0.

## Structure checks (verified by a one-off script, 2026-12-05)

All three are UTF-8 without BOM, carry the same text and the same syllable start times, and no
syllable begins with a detached vowel mark. The audio is silent.

| File | Checked against | Result | Not covered |
|---|---|---|---|
| `sample.txt` | [UltraStar format 1.1.0](https://usdx.eu/format/): headers, note lines `type start length pitch text`, `E`, no BOM; `#BPM` is four times the nominal tempo, `#GAP` in ms | passes | The page states no rule for spaces between words; a trailing space is our convention (unverified) |
| `sample.lrc` | [LRC, enhanced (A2) form](https://en.wikipedia.org/wiki/LRC_(file_format)): `[mm:ss.xx]` line tag, `<mm:ss.xx>` word tags | passes | No formal spec exists. Tags between syllables inside a word, and the closing tag after the last syllable, are unverified in any player |
| `sample.ass` | [Aegisub tags](https://aegisub.org/docs/latest/ass_tags/): `\k` per syllable in centiseconds; section and field counts | passes | Rendered in mpv on 2026-12-08 (see results). `Encoding: -1` is a libass extension, not part of that page |

## Results per format

ASS: seen 2026-12-08 by the assistant in PNG frames at 2.2 s, 4 s and 6.1 s, rendered by mpv
v0.42.0-269-gafd386480 (Windows, shinchiro build linked from mpv.io) over a gray 1280x720
background with `--vo=image`, not in the live player window. The user then accepted the result; their
reply did not say whether they viewed the 4 s image or ran live playback. The other two columns are
expectations, not display results.

| Question | UltraStar Deluxe | LRC (foobar2000 + ESLyric) | ASS (mpv) |
|---|---|---|---|
| Right-to-left word and syllable order | not tested (expected wrong, from source) | not tested (unknown) | right (rendered frames) |
| Nikud attached to the right letter | not tested (doubtful) | not tested (unknown) | right (rendered frames) |
| Highlight moves syllable by syllable, right to left | not tested (expected left to right, from source) | not tested (unknown) | right, also inside words; no letters shift between the frames |
| Ease of setup for family | not tested (unverified) | not tested (unverified) | unpacked folder plus a command line; family hand-off untried |

To repeat a frame (PowerShell, in `data\spikes\karaoke`; change `--start` for other times). This
command shape was rerun for the 4 s frame on 2026-12-08:

    & "C:\path\to\mpv.com" --no-config "av://lavfi:color=c=gray:s=1280x720:d=10" --sub-file=sample.ass --start=4 --frames=1 --vo=image --vo-image-format=png --vo-image-outdir=frames

The frame is saved as `frames\00000001.png`; a later run into the same folder overwrites it.

Setup effort for the untested players (unverified): UltraStar Deluxe is a game with an installer or
portable zip and a song folder. The LRC route needs a player plus a separately installed component.
For family, mpv would need a shortcut, a script or a burned-in video (none tried).

## Right-to-left risks, from source reading

1. **UltraStar Deluxe v2026.12.0** (verified in source).
   [`UFont.pas`](https://github.com/UltraStar-Deluxe/USDX/blob/v2026.12.0/src/base/UFont.pas)
   (`TFTFont.Render`) draws one glyph per code point, left to right, with no bidirectional
   reordering or shaping step there.
   [`ULyrics.pas`](https://github.com/UltraStar-Deluxe/USDX/blob/v2026.12.0/src/base/ULyrics.pas)
   places syllables left to right in time order and the slide effect fills from the left. Expected:
   Hebrew reads backwards. Reversing letters in the file could not fix the syllable positions.
   Nikud placement without shaping, and font coverage, are unverified. Other UltraStar-format
   games were not checked.
2. **ASS in libass** (verified in 0.17.4 source). Each `\k` starts a new run. With the usual
   `Encoding` values the base direction is left-to-right and, without whole-line layout,
   `ass_shaper_reorder` in
   [`ass_shaper.c`](https://github.com/libass/libass/blob/0.17.4/libass/ass_shaper.c) reorders run
   by run, so each piece reads correctly but the pieces stay in left-to-right order. Run-by-run is
   the default since 0.16.0 ([changelog](https://github.com/libass/libass/blob/master/Changelog)).
   `Encoding: -1` selects automatic base direction and whole-line layout
   (`ass_resolve_base_direction`, `ass_shaper_set_base_direction` in the same file).
3. `Encoding: -1` is libass only. VSFilter-based players are expected to show it wrong (unverified).
4. Automatic direction follows the text. A line starting with Latin letters (kept text) would
   likely be laid out left to right. Writing kept text in Hebrew letters, or a leading U+200F mark,
   should avoid it (unverified).
5. Smooth sweep (`\kf`) fills from the left inside each syllable
   ([`ass_parse.c`](https://github.com/libass/libass/blob/0.17.4/libass/ass_parse.c),
   `ass_process_karaoke_effects`). It reverses only when rotation is between 90 and 270 degrees.
   [libass issue 406](https://github.com/libass/libass/issues/406) reports this left-to-right fill
   on Hebrew and Arabic text, and a maintainer comment there gives `{\frz180\frx180\fry180}` (libass
   0.15.0 and later) for a right-to-left fill. We use `\k` (instant), which avoids this.
6. **LRC.** No source found says anything about Hebrew in ESLyric. Its enhanced LRC support rests on
   the author's [forum thread](https://hydrogenaudio.org/index.php/topic,122571.0.html), an old
   version of the post. mpv is not a candidate for LRC highlighting: FFmpeg's
   [`lrcdec.c`](https://github.com/FFmpeg/FFmpeg/blob/master/libavformat/lrcdec.c) reads only the
   `[..]` line times and passes the rest through as plain text (verified); what mpv then shows is
   unverified.

## Fields needed per syllable

| Field | ASS | Enhanced LRC | UltraStar |
|---|---|---|---|
| Vowelled Hebrew text, marks kept with their letter | yes | yes | yes |
| Start time | from line start plus earlier durations | yes | yes, in beats |
| Duration | yes (gaps need an empty `\k`) | until the next tag | yes, in beats |
| Ends a word (space) | yes | yes | yes |
| Ends a displayed line | yes (one event per line) | yes | yes (`- beat`) |
| Pitch (semitones from C4) | no | no | yes |

Per song: title, artist, audio file name. The song model should keep start, duration, word end,
line end and pitch, which covers all three.

## Instructions for viewing

Run the script first if `data/spikes/karaoke/` is empty. Download only from the pages below. mpv is
installed locally; foobar2000 and UltraStar Deluxe were not downloaded or run.

**1. mpv (the chosen player; live playback).** Get a Windows build from <https://mpv.io/installation/> (the page links
third-party builds, for example shinchiro's) and unpack it. In PowerShell, in
`data\spikes\karaoke`, with the path to your `mpv.exe`:

    & "C:\path\to\mpv.exe" --force-window --sub-auto=no --sub-file=sample.ass --start=4 --pause sample.wav

Take a screenshot (Win+Shift+S), then press Space to watch it play; restart without `--start` and
`--pause` to see it from the beginning.

**2. LRC (optional, not tested).** All steps here are unverified; I have not run foobar2000 or ESLyric.

1. Install foobar2000 from <https://www.foobar2000.org/download>.
2. Download the ESLyric component from <https://github.com/ESLyric/release/releases>. Take the build
   matching your foobar2000 (32-bit or 64-bit).
3. In foobar2000: File, Preferences, Components, Install, choose the downloaded file, then Apply.
4. Restart foobar2000 when it asks (or close and reopen it). The component loads only after that.
5. Add the panel: View, Layout, enable layout editing mode, right-click an area, replace or add a UI
   element, choose the ESLyric panel, then turn editing mode off. Panel help (in Chinese):
   <https://github.com/ESLyric/release/wiki>.
6. Open `sample.wav` and play it. `sample.lrc` beside it should be picked up; if not, look in the
   panel's right-click menu for loading or searching a local lyric file.
7. Pause at about 4 s and take a screenshot.

**3. UltraStar Deluxe (optional, not tested).** Get it from <https://usdx.eu/> (the portable zip should be enough). The
folder and menu steps below are unverified.

1. Unpack it, and copy `sample.txt` and `sample.wav` into a new folder `sample` inside its `songs`
   folder.
2. Start the game, choose the sing mode and pick "Hebrew display test".
3. If it asks for player setup, choose one player with any name. If it asks for microphone or
   recording setup, skip it or accept the defaults; singing and scoring do not matter here
   (unverified). If it will not start the song without a microphone, note that under setup.
4. Take a screenshot while the second word is highlighted (about 4 s).

**What to look for at about 4 s, in each screenshot:**

- Order: הַשֶּׁמֶשׁ is the rightmost word and הַיָּם the leftmost; letters inside words read normally
  (the final mem ם is at the far left).
- Nikud: every mark sits under, over or inside its own letter. Check שֶּׁ (segol below, dagesh inside,
  dot on the upper right) and יָּ.
- Highlight: in mpv with `sample.ass`, sung syllables are **yellow** and unsung ones **white** (black
  outline). The rightmost word הַשֶּׁמֶשׁ and the עוֹ at the right of the second word should be
  yellow; לָה and everything to its left should be white. foobar2000 and UltraStar use their own
  theme colours (unverified); there, judge which syllables differ in colour from the unsung ones.
- Motion (watch it play): one syllable at a time turns to the sung colour, moving right to left,
  including inside a word, with no letters jumping or spacing changing.
- Setup: note how long it took and whether a family member could repeat it.

## Open

- Live playback in the mpv window is not confirmed.
- foobar2000/ESLyric and UltraStar Deluxe are untested (the user accepted skipping them).
- How to hand it to family (a launch script, or a video with the subtitles burned in;
  neither tried).
- How to write a split held note (a bend) in each format.
