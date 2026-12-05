"""Throwaway spike: run Phonikud and ReNikud on data/spikes/phonology/lines.txt.

Run: .venv/Scripts/python.exe -I try_tools.py
Writes data/spikes/phonology/review.md; never overwrites it (it holds hand marks).
"""
import os
import re
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA = HERE.parents[1] / "data" / "spikes" / "phonology"
os.environ["HF_HOME"] = str(HERE / ".venv" / "hf")  # models stay in the venv

from huggingface_hub import hf_hub_download
from phonikud import phonemize
from phonikud_onnx import Phonikud
from renikud_onnx import G2P

VOWELS = "aeiou"
STRESS = "ˈ"
UNITS = re.compile("tʃ|dʒ|ts|.")


def syllabify(ipa):
    """IPA word -> 'sha.ˈlom'. Neither tool returns syllables, so split here:
    one syllable per vowel; between vowels the last consonant opens the next one."""
    units, stressed, pending = [], None, False
    for u in UNITS.findall(ipa):
        if u == STRESS:
            pending = True
            continue
        if u in VOWELS and pending:
            stressed, pending = len(units), False
        if u.isalpha() or u == "ʔ":
            units.append(u)
    nuclei = [i for i, u in enumerate(units) if u in VOWELS]
    if not nuclei:
        return "".join(units) + " (no vowel)"
    starts = [0] + [n - 1 if n - 1 > prev else n for prev, n in zip(nuclei, nuclei[1:])]
    ends = starts[1:] + [len(units)]
    return ".".join(
        (STRESS if stressed is not None and a <= stressed < b else "") + "".join(units[a:b])
        for a, b in zip(starts, ends)
    )


def optional_marks(vocalized_word):
    """Optional-syllable hints readable from Phonikud's vowelled output (our derivation)."""
    found = []
    if "ֽ" in vocalized_word:
        found.append("vocal shva")
    if re.search("[ֱֲֳ]", vocalized_word):
        found.append("hataf")
    plain = re.sub("[ֽ֫|]", "", vocalized_word)
    if re.search("(ח|ע|הּ)ַ$|הַּ$", plain):
        found.append("furtive patah")
    return ", ".join(found)


def words(text):
    return [w for w in (w.strip(".,!?;:") for w in text.split()) if w]


def main():
    lines, category = [], ""
    for raw in (DATA / "lines.txt").read_text(encoding="utf-8").splitlines():
        if raw.startswith("#"):
            category = raw.lstrip("# ")
        elif raw.strip():
            lines.append((category, raw.strip()))

    t = time.perf_counter()
    phonikud = Phonikud(hf_hub_download("Phonikud/phonikud-onnx", "phonikud-1.0.int8.onnx"))
    t1 = time.perf_counter()
    renikud = G2P()
    print(f"load (incl. any download): phonikud {t1 - t:.1f}s, renikud {time.perf_counter() - t1:.1f}s")

    out, secs, total, differ = [], [0.0, 0.0], 0, 0
    for n, (category, line) in enumerate(lines, 1):
        t = time.perf_counter()
        voc = phonikud.add_diacritics(line)
        p_ipa = phonemize(voc)
        t1 = time.perf_counter()
        r_ipa = renikud.phonemize(line)
        secs[0] += t1 - t
        secs[1] += time.perf_counter() - t1
        src, vw, p, r = words(line), words(voc), words(p_ipa), words(r_ipa)
        if not len(src) == len(vw) == len(p) == len(r):
            sys.exit(f"word count mismatch on line {n}: {len(src)} {len(vw)} {len(p)} {len(r)}")
        out += [f"## Line {n} ({category})", "", line, "",
                f"Phonikud vowelled: {voc}", "",
                f"- Phonikud raw: `{p_ipa}`", f"- ReNikud raw: `{r_ipa}`", "",
                "| id | word | Phonikud | ReNikud | optional (Phonikud) | verdict |",
                "|---|---|---|---|---|---|"]
        for i, (s, v, a, b) in enumerate(zip(src, vw, p, r), 1):
            a, b = syllabify(a), syllabify(b)
            total += 1
            differ += a != b
            flag = "" if a == b else " **differ**"
            out.append(f"| {n}.{i} | {s} | {a} | {b}{flag} | {optional_marks(v)} |  |")
        out.append("")

    header = f"""# Hebrew sound tool review

{len(lines)} lines, {total} words. The tools disagree on {differ} words.

Fill the **verdict** column for every word:

- `+` both tools right (syllables and stress)
- `P` only Phonikud right
- `R` only ReNikud right
- otherwise type the correct form, e.g. `sha.'lom`

Typing a correct form: separate syllables with `.`, put `'` before the stressed syllable.
In the phonemes, `j` is the "y" sound (`ja` as in *yard*); you may type `y` or `j`.
Plain letters are fine: `x` for χ, `r` for ʁ, `sh` for ʃ, `ts`, `'` stress.
The glottal stop (ʔ) may be left out.
Judge the form as normally spoken. If a syllable may also be dropped or added when sung,
put it in parentheses, e.g. `(ve).a.'ni`; the "optional" column shows what Phonikud's marks suggest.
Agreement between the tools does not mean they are right, so check those rows too.

Syllable splits were made by the spike script from each tool's phonemes (one per vowel);
a wrong split with the right vowels is the script's fault, so note it as `split`.

"""
    target = DATA / "review.md"
    if target.exists():
        print(f"{target} exists, not overwritten")
    else:
        target.write_text(header + "\n".join(out), encoding="utf-8")
    print(f"lines {len(lines)}, words {total}, differ {differ}")
    print(f"inference: phonikud {secs[0]:.2f}s, renikud {secs[1]:.2f}s")


if __name__ == "__main__":
    main()
