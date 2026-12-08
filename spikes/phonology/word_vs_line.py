"""ReNikud on a whole line vs on each word alone, scored against the user's review sheet.

Run with the spike venv: <venv>/Scripts/python.exe -I -B word_vs_line.py DATA_DIR MODEL_ONNX
DATA_DIR holds lines.txt and review.md. Reads only, prints only. CPU.
"""
import io
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from renikud_onnx import G2P
from try_tools import STRESS, syllabify, words

assert isinstance(sys.stdout, io.TextIOWrapper)
sys.stdout.reconfigure(encoding="utf-8")
data, g2p = Path(sys.argv[1]), G2P(sys.argv[2])


def sylls(form):
    return form.split(".")


def vowels(form):
    return [re.sub("[^aeiou]", "", s) for s in sylls(form)]


def stress(form):
    """Stressed syllable as (from start, from end)."""
    i = next((i for i, s in enumerate(sylls(form)) if STRESS in s), None)
    return (None, None) if i is None else (i, len(sylls(form)) - 1 - i)


def same_stress(a, b):
    return any(x is not None and x == y for x, y in zip(stress(a), stress(b)))


def key(form):
    """Sounds and stress, ignoring where our splitter put the boundaries."""
    return form.replace(".", "").replace(STRESS, ""), stress(form)


rows = {}  # id -> (word, phonikud, renikud, verdict)
for raw in (data / "review.md").read_text(encoding="utf-8").splitlines():
    c = [x.strip().replace(" **differ**", "") for x in raw.split("|")]
    if len(c) == 8 and re.fullmatch(r"\d+\.\d+", c[1]):
        rows[c[1]] = (c[2], c[3], c[4], c[6])

lines = [x.strip() for x in (data / "lines.txt").read_text(encoding="utf-8").splitlines()
         if x.strip() and not x.startswith("#")]

res = []  # (id, word, line form, alone form, reference, other reviewed forms)
for n, line in enumerate(lines, 1):
    for i, (w, out) in enumerate(zip(words(line), words(g2p.phonemize(line)), strict=True), 1):
        word, p, r, verdict = rows[f"{n}.{i}"]
        in_line, alone = syllabify(out), syllabify(g2p.phonemize(w))
        assert word == w and in_line == r, (n, i, in_line, r)  # reproduces the sheet
        assert verdict in ("+", "P", "R"), verdict
        ref = "ˈʃaʁ" if f"{n}.{i}" == "2.7" else p if verdict == "P" else r
        res.append((f"{n}.{i}", w, in_line, alone, ref, {p, r} - {ref}))

total = len(res)
diff = [x for x in res if x[2] != x[3]]
print(f"words {total}, alone != line: {len(diff)}")
print(f"  syllable count differs: {sum(len(sylls(a)) != len(sylls(b)) for _, _, a, b, *_ in diff)}")
print(f"  syllable count or vowels differ: {sum(vowels(a) != vowels(b) for _, _, a, b, *_ in diff)}")
print(f"  stress differs: {sum(not same_stress(a, b) for _, _, a, b, *_ in diff)}")
print(f"  sounds differ: {sum(key(a)[0] != key(b)[0] for _, _, a, b, *_ in diff)}")

unjudged = [x for x in res if key(x[3]) not in {key(f) for f in x[5] | {x[4]}}]
judged = [x for x in res if x not in unjudged]
for name, col in (("line", 2), ("alone", 3)):
    for label, rs in (("all words, against the reference", res), ("judged words only", judged)):
        s = sum(vowels(x[col]) == vowels(x[4]) for x in rs)
        t = sum(same_stress(x[col], x[4]) for x in rs)
        f = sum(key(x[col]) == key(x[4]) for x in rs)
        print(f"{name:5} {label}: syllables {s}/{len(rs)}, stress {t}/{len(rs)}, full {f}/{len(rs)}")

print("differing words (id, word, line, alone, reference, status of alone):")
for x in diff:
    status = "unjudged" if x in unjudged else "right" if key(x[3]) == key(x[4]) else "wrong"
    print(" ", x[0], x[1], x[2], x[3], x[4], status)
print("unjudged ids:", [x[0] for x in unjudged])
