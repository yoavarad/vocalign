"""Throwaway spike: one vowelled Hebrew line in three karaoke formats plus silent audio."""
import wave
from pathlib import Path

OUT = Path(__file__).resolve().parents[2] / "data" / "spikes" / "karaoke"

# Invented line "the sun rises over the sea": (syllable, length in 0.1 s, pitch, 0 = C4).
# A trailing space marks the end of a word.
SYLLABLES = [
    ("הַ", 5, 0), ("שֶּׁ", 8, 2), ("מֶשׁ ", 6, 4),
    ("עוֹ", 5, 5), ("לָה ", 10, 7),
    ("עַל ", 5, 5),
    ("הַ", 5, 4), ("יָּם", 16, 0),
]
FIRST = 20  # first syllable starts at 2.0 s
LINE = "".join(s for s, _, _ in SYLLABLES)
TOTAL_SECONDS = 10


def timed():
    """Yield (syllable, start, length, pitch); times in tenths of a second."""
    start = FIRST
    for syl, length, pitch in SYLLABLES:
        yield syl, start, length, pitch
        start += length


def ultrastar():
    # One file beat lasts 60 / (BPM * 4) s, so BPM 150 gives 0.1 s. GAP is in ms.
    head = [
        "#VERSION:1.1.0", "#TITLE:Hebrew display test", "#ARTIST:vocalign",
        "#LANGUAGE:Hebrew", "#AUDIO:sample.wav", "#MP3:sample.wav",
        "#BPM:150", f"#GAP:{FIRST * 100}",
    ]
    notes = [f": {start - FIRST} {length} {pitch} {syl}" for syl, start, length, pitch in timed()]
    return "\n".join(head + notes + ["E"]) + "\n"


def lrc_time(tenths):
    minutes, rest = divmod(tenths, 600)
    return f"{minutes:02d}:{rest / 10:05.2f}"


def lrc():
    words = "".join(f"<{lrc_time(start)}>{syl}" for syl, start, _, _ in timed())
    end = FIRST + sum(length for _, length, _ in SYLLABLES)
    return (
        "[ti:Hebrew display test]\n[ar:vocalign]\n"
        f"[{lrc_time(FIRST)}]{words}<{lrc_time(end)}>\n"
    )


def ass():
    # Encoding -1: libass takes the line direction from the text and lays out the
    # whole line, so the \k pieces are ordered right to left.
    lead = 100  # line appears 1 s before the first syllable (centiseconds)
    karaoke = f"{{\\k{lead}}}" + "".join(f"{{\\k{length * 10}}}{syl}" for syl, length, _ in SYLLABLES)
    return f"""[Script Info]
ScriptType: v4.00+
PlayResX: 1280
PlayResY: 720
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Karaoke,Arial,96,&H0000FFFF,&H00FFFFFF,&H00000000,&H00000000,0,0,0,0,100,100,0,0,1,3,0,5,40,40,40,-1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
Dialogue: 0,0:00:01.00,0:00:09.00,Karaoke,,0,0,0,,{karaoke}
"""


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for name, text in (("sample.txt", ultrastar()), ("sample.lrc", lrc()), ("sample.ass", ass())):
        (OUT / name).write_text(text, encoding="utf-8", newline="\n")
    with wave.open(str(OUT / "sample.wav"), "wb") as audio:
        audio.setnchannels(1)
        audio.setsampwidth(2)
        audio.setframerate(44100)
        audio.writeframes(bytes(2 * 44100 * TOTAL_SECONDS))
    print(LINE)
    for path in sorted(OUT.iterdir()):
        print(path, path.stat().st_size)


if __name__ == "__main__":
    main()
