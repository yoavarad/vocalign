"""THROWAWAY SPIKE (step 0, task 5): syllable onset error on one song. Not product code.

    python evaluate.py selftest          invented input, needs no packages or models
    python evaluate.py check   SONG      match labels.txt to lyrics.txt (no models)
    python evaluate.py run     SONG      separate, align, pitch -> data/spikes/audio/SONG/
    python evaluate.py compare SONG      predictions against labels.txt

SONG is a folder name under data/songs/. labels.txt is the user-corrected export of the
syllable label suggester ("word 2/2", optionally " ?"). Output never holds lyric words.
"""
import hashlib
import json
import os
import re
import statistics
import sys
import tempfile
import unicodedata
from pathlib import Path

LIMIT_MS = 150
SR = 16000  # aligner and pitch sample rate
FRAME = 320  # aligner hop in samples (20 ms)
MAX_SHIFT_S = 2.0  # a label this far from its suggestion is not that syllable (judgment)
ALIGNER_WEIGHTS = "wav2vec2_fairseq_large_lv60k_asr_ls960.pth"
SECTION_NAMES = ("pre-chorus", "chorus", "verse", "bridge", "intro", "outro", "hook")


def data_dir():
    for parent in Path(__file__).resolve().parents:
        if (parent / "data" / "songs").is_dir():
            return parent / "data"
    sys.exit("no data/songs folder found above this script")


# ---------- text (standard library only) ----------

def letters(word):
    """The characters the aligner knows: A-Z and apostrophe."""
    word = unicodedata.normalize("NFKD", word.replace("’", "'")).upper()
    return "".join(c for c in word if "A" <= c <= "Z" or c == "'")


def syllable_count(word, cmu):
    prons = cmu.get(word.lower()) or cmu.get(word.lower().strip("'"))
    if prons:
        return max(1, sum(p[-1].isdigit() for p in prons[0]))
    groups = re.findall(r"[AEIOUY]+", word)
    silent_e = word.endswith("E") and not word.endswith("LE") and len(groups) > 1
    return max(1, len(groups) - silent_e)


def syllable_starts(word, n):
    """Character index where each of n syllables starts, judged from the spelling."""
    n = min(n, len(word))
    groups = [m.span() for m in re.finditer(r"[AEIOU]+|(?<!^)Y", word)]
    if len(groups) > n and word.endswith("E") and groups[-1] == (len(word) - 1, len(word)):
        groups.pop()
    while len(groups) > n:
        i = min(range(len(groups) - 1), key=lambda k: groups[k + 1][0] - groups[k][1])
        groups[i:i + 2] = [(groups[i][0], groups[i + 1][1])]
    starts = [0]
    for (_, end), (nxt, _) in zip(groups, groups[1:], strict=False):
        if nxt - end >= 2 and word[nxt - 2:nxt] in ("TH", "SH", "CH", "PH", "WH"):
            starts.append(nxt - 2)
        else:
            starts.append(nxt - 1 if nxt > end else nxt)
    # Fewer vowel groups than syllables: split between adjacent vowels first.
    spare = [i for a, b in groups for i in range(a + 1, b)]
    spare += [i for i in range(1, len(word)) if i not in spare]
    for i in spare:
        if len(starts) < n and i not in starts:
            starts.append(i)
    return sorted(starts)


def parse_lyrics(text, cmu):
    """Return lines: {no, section, words: [{no, text, starts}]}; no = line in the file."""
    raw = [line.strip() for line in text.splitlines()]
    has_headers = any(re.fullmatch(r"\[.*\]", line) for line in raw)
    sections, lines, new = [], [], True
    for number, line in enumerate(raw, 1):
        header = re.fullmatch(r"\[(.*)\]", line)
        if header:
            name = header.group(1).lower()
            sections.append(next((s for s in SECTION_NAMES if s in name), "other"))
            new = False
            continue
        if not line:
            new = new or not has_headers
            continue
        if new or not sections:
            sections.append("unnamed")
            new = False
        # Hyphens split words, as in the suggester.
        tokens = [t for t in re.split(r"[\s\-]+", line) if any(c.isalnum() for c in t)]
        words = []
        for wno, token in enumerate(tokens, 1):
            w = letters(token)
            starts = syllable_starts(w, syllable_count(w, cmu)) if w.strip("'") else []
            words.append({"no": wno, "text": w if starts else "", "starts": starts})
        lines.append({"no": number, "section": f"{len(sections)}:{sections[-1]}", "words": words})
    return lines


def syllable_ids(lines):
    """{(line, word, syllable): section}"""
    return {(ln["no"], w["no"], s): ln["section"]
            for ln in lines for w in ln["words"] for s in range(1, len(w["starts"]) + 1)}


def parse_labels(text):
    """Suggester label file. Returns (labels in time order, [unreadable row numbers])."""
    labels, bad = [], []
    for row, line in enumerate(text.splitlines(), 1):
        if not line.strip() or line.startswith("\\"):  # "\" rows: spectral selection
            continue
        parts = line.split("\t")
        label = re.fullmatch(r"\s*(.+?)\s+(\d+)/(\d+)([\s?]*)", parts[-1])
        try:
            start = float(parts[0].replace(",", "."))
        except ValueError:
            start = None
        if len(parts) < 3 or not label or start is None or not 1 <= int(label[2]) <= int(label[3]):
            bad.append(row)
            continue
        labels.append({"row": row, "time": start, "word": letters(label[1]).replace("'", ""),
                       "n": int(label[2]), "of": int(label[3]), "doubt": "?" in label[4]})
    return sorted(labels, key=lambda x: x["time"]), bad


def lyric_syllables(lines):
    """Our syllables in lyric order, in the same shape as parsed labels."""
    return [{"id": (ln["no"], w["no"], n), "word": w["text"].replace("'", ""), "n": n,
             "of": len(w["starts"])}
            for ln in lines for w in ln["words"] for n in range(1, len(w["starts"]) + 1)]


def fits(label, syl):
    """Same word and syllable; if the splits differ only the first syllable is comparable."""
    return (label["word"] == syl["word"] and label["n"] == syl["n"]
            and (label["of"] == syl["of"] or label["n"] == 1))


def ref_ranges(syls, ref):
    """(earliest, latest) reference time per syllable; open between known neighbours."""
    low, high, last = [], [], float("-inf")
    for syl in syls:
        last = ref.get(syl["id"], last)
        low.append(last)
    last = float("inf")
    for syl in reversed(syls):
        last = ref.get(syl["id"], last)
        high.append(last)
    return list(zip(low, high[::-1], strict=True))


def distance(time, span):
    return max(span[0] - time, time - span[1], 0.0)


def match_labels(labels, syls, ref):
    """In-order matching: [(label, syllable)]. Most pairs first, then closest to ref times.

    ref is {id: seconds}: it tells repeated text apart and no pair may be farther than
    MAX_SHIFT_S from it. Without ref the earliest occurrence wins.
    """
    spans = ref_ranges(syls, ref) if ref else [(float("-inf"), float("inf"))] * len(syls)

    def paired(i, j):
        count, cost = score[i][j]
        return count + 1, cost - distance(labels[i]["time"], spans[j])

    def allowed(i, j):
        return (fits(labels[i], syls[j])
                and distance(labels[i]["time"], spans[j]) <= MAX_SHIFT_S)

    score = [[(0, 0.0)] * (len(syls) + 1) for _ in range(len(labels) + 1)]
    for i in range(len(labels)):
        for j in range(len(syls)):
            best = max(score[i][j + 1], score[i + 1][j])
            score[i + 1][j + 1] = max(best, paired(i, j)) if allowed(i, j) else best
    pairs, i, j = [], len(labels), len(syls)
    while i and j:
        if score[i][j] == score[i][j - 1]:
            j -= 1
        elif score[i][j] == score[i - 1][j]:
            i -= 1
        else:
            i, j = i - 1, j - 1
            pairs.append((labels[i], syls[j]))
    return pairs[::-1]


def too_far_rows(labels, syls, ref):
    """Rows whose text fits some syllable, but every such syllable is out of range."""
    if not ref:
        return []
    spans = ref_ranges(syls, ref)
    rows = []
    for label in labels:
        gaps = [distance(label["time"], span)
                for syl, span in zip(syls, spans, strict=True) if fits(label, syl)]
        if gaps and min(gaps) > MAX_SHIFT_S:
            rows.append(label["row"])
    return sorted(rows)


def unchanged_rows(labels, suggested, tolerance=0.001):
    """Rows of labels identical to a suggestion (same text and time; "?" ignored)."""
    left, rows = list(suggested), set()
    for label in labels:
        for i, other in enumerate(left):
            if (all(label[k] == other[k] for k in ("word", "n", "of"))
                    and abs(label["time"] - other["time"]) <= tolerance):
                rows.add(label["row"])
                del left[i]
                break
    return rows


def split_differs(labels, syls):
    """Rows whose syllable count is not one we have for that word."""
    ours = {}
    for syl in syls:
        ours.setdefault(syl["word"], set()).add(syl["of"])
    return [x["row"] for x in labels if x["word"] in ours and x["of"] not in ours[x["word"]]]


def read_pred(path):
    """pred.txt written by run: {(line, word, syllable): onset seconds}."""
    rows = (line.split("\t") for line in path.read_text(encoding="utf-8").splitlines())
    return {tuple(map(int, name.split("."))): float(on) for on, _, name in rows}


def name_of(key):
    return ".".join(map(str, key))


# ---------- checks and numbers ----------

def find_matches(pattern, text, max_rate):
    """Approximate substring search: [(error rate, start, end)] of good end points."""
    prev = [(i, 0) for i in range(len(pattern) + 1)]  # (distance, start in text)
    found = []
    for j, char in enumerate(text, 1):
        cur = [(0, j)]
        for i, p in enumerate(pattern, 1):
            cur.append(min(
                (prev[i - 1][0] + (p != char), prev[i - 1][1]),
                (prev[i][0] + 1, prev[i][1]),
                (cur[i - 1][0] + 1, cur[i - 1][1]),
            ))
        prev = cur
        rate = cur[-1][0] / len(pattern)
        if rate <= max_rate:
            found.append((rate, cur[-1][1], j))
    return found


def repeat_report(lines, heard, max_rate=0.35, min_len=10):
    """Compare how often each printed line occurs with how often it is recognised.

    Returns (mismatches [(line numbers, printed, heard)], unchecked line numbers).
    """
    printed, unchecked = {}, []
    for ln in lines:
        key = "".join(w["text"] for w in ln["words"]).replace("'", "")
        if len(key) < min_len:
            unchecked.append(ln["no"])
        else:
            printed.setdefault(key, []).append(ln["no"])
    heard = re.sub(r"[^A-Z]", "", heard)
    candidates = sorted(
        ((rate, -len(key), start, end, key)
         for key in printed for rate, start, end in find_matches(key, heard, max_rate)))
    taken, counts = [], dict.fromkeys(printed, 0)
    for _, _, start, end, key in candidates:
        if all(min(end, e) - max(start, s) <= 0.25 * min(end - start, e - s) for s, e in taken):
            taken.append((start, end))
            counts[key] += 1
    wrong = [(nos, len(nos), counts[key]) for key, nos in printed.items() if counts[key] != len(nos)]
    return sorted(wrong), unchecked


def uncovered_spans(active, covered, step, min_len=4.0, pad=1.0):
    """Spans (s, e) where the vocal track is loud but no aligned word is near."""
    spans, start = [], None
    for i, loud in enumerate([*active, False]):
        t = i * step
        free = loud and not any(s - pad <= t <= e + pad for s, e in covered)
        if free and start is None:
            start = t
        elif not free and start is not None:
            if t - start >= min_len:
                spans.append((start, t))
            start = None
    return spans


def p90(values):
    if len(values) == 1:
        return values[0]
    return statistics.quantiles(values, n=10, method="inclusive")[-1]


def error_table(truth, pred, sections):
    """Rows (section, n, median |err|, p90 |err|, median signed err, count over limit)."""
    groups = {}
    for key, true_time in truth.items():
        if key in pred and key in sections:
            err = (pred[key] - true_time) * 1000
            groups.setdefault(sections[key], []).append(err)
            groups.setdefault("ALL", []).append(err)
    rows = []
    for section in sorted(groups, key=lambda s: (s == "ALL", int(s.split(":")[0]) if ":" in s else 0)):
        errors = groups[section]
        size = [abs(e) for e in errors]
        rows.append((section, len(errors), statistics.median(size), p90(size),
                     statistics.median(errors), sum(s > LIMIT_MS for s in size)))
    return rows


# ---------- commands ----------

def load_cmu(required):
    try:
        import cmudict
    except ImportError:
        if required:
            sys.exit("cmudict is not installed (see requirements-eval.txt)")
        print("note: cmudict not installed; syllable numbers above 1 are only roughly checked")
        return {}
    return cmudict.dict()


def load_song(song, required_cmu):
    folder = data_dir() / "songs" / song
    lyrics = (folder / "lyrics.txt").read_text(encoding="utf-8-sig")
    return folder, parse_lyrics(lyrics, load_cmu(required_cmu))


def out_dir(song):
    return data_dir() / "spikes" / "audio" / song


def input_hashes(folder):
    hashes = {}
    for name in ("lyrics.txt", "song.wav"):
        path = folder / name
        hashes[name] = hashlib.sha256(path.read_bytes()).hexdigest() if path.exists() else None
    return hashes


def verify_inputs(folder, out, required):
    """Refuse predictions made from other inputs. required: there must be predictions."""
    record = out / "inputs.json"
    if not record.exists():
        if required:
            sys.exit("no finished run for this song: use the run command first")
        return
    old, new = json.loads(record.read_text(encoding="utf-8")), input_hashes(folder)
    changed = [name for name in new if old.get(name) != new[name]]
    if changed:
        sys.exit(f"changed since the last run: {', '.join(changed)}. Use the run command again")


def load_truth(folder, lines, need_suggested=False):
    """Match labels.txt to our syllables and report everything that does not match.

    Returns ({id: onset}, {id: section}, ids changed from the suggestion or None).
    """
    path = folder / "labels.txt"
    if not path.exists():
        sys.exit("labels.txt is missing: correct the suggested labels first "
                 "(docs/research/audio.md)")
    labels, bad = parse_labels(path.read_text(encoding="utf-8-sig"))
    syls = lyric_syllables(lines)
    suggested_path, suggested, ref = folder / "suggested.txt", None, {}
    if suggested_path.exists():
        suggested, suggested_bad = parse_labels(suggested_path.read_text(encoding="utf-8-sig"))
        ref = {s["id"]: x["time"] for x, s in match_labels(suggested, syls, {})}
    if need_suggested and not ref:
        sys.exit("suggested.txt is missing or has no usable label: without it repeats cannot "
                 "be told apart independently of the predictions")
    pairs = match_labels(labels, syls, ref)
    matched = {x["row"] for x, _ in pairs}
    unmatched = sorted(x["row"] for x in labels if x["row"] not in matched)
    differs = split_differs(labels, syls)
    far = too_far_rows(labels, syls, ref)
    print(f"labels read: {len(labels)}; matched: {len(pairs)}; marked '?': "
          f"{sum(x['doubt'] for x in labels)}; syllables without a label: {len(syls) - len(pairs)}")
    print(f"unreadable rows: {len(bad)} {bad}")
    print(f"unmatched labels: {len(unmatched)}, rows {unmatched}")
    print(f"of those, rejected as more than {MAX_SHIFT_S:g} s from any suggestion: "
          f"{len(far)}, rows {far}")
    print(f"labels split differently from ours: {len(differs)}, rows {differs} "
          f"(not compared: {len(set(differs) - matched)})")
    changed = None
    if suggested is None:
        print("suggested.txt is missing: repeated text goes to the earliest occurrence, no "
              "distance limit, and the number of labels the user changed is UNKNOWN")
    else:
        same = unchanged_rows(labels, suggested)
        changed = {s["id"] for x, s in pairs if x["row"] not in same}
        print(f"suggestions: {len(suggested)} (unreadable rows {suggested_bad}, split differently "
              f"from ours: {len(split_differs(suggested, syls))})")
        print(f"labels changed or added by the user: {len(labels) - len(same)} of {len(labels)}; "
              f"among matched: {len(changed)} of {len(pairs)}")
    truth = {s["id"]: x["time"] for x, s in pairs}
    return truth, syllable_ids(lines), changed


def check(song):
    folder, lines = load_song(song, required_cmu=False)
    verify_inputs(folder, out_dir(song), required=False)
    words = [w for ln in lines for w in ln["words"]]
    print(f"lines {len(lines)}, words {len(words)}, syllables {len(syllable_ids(lines))}, "
          f"words without letters (spell out digits) {sum(not w['text'] for w in words)}")
    per_section = {}
    for ln in lines:
        per_section.setdefault(ln["section"], []).append(ln["no"])
    for section, numbers in per_section.items():
        print(f"section {section}: file lines {numbers[0]}-{numbers[-1]}")
    truth, sections, _ = load_truth(folder, lines)
    for section in per_section:
        print(f"labels in section {section}: {sum(sections.get(k) == section for k in truth)}")


def offline_env(data):
    """Must run before the model packages are imported. HF_HUB_OFFLINE=0 allows downloads."""
    os.environ.setdefault("TORCH_HOME", str(data / "cache" / "torch"))
    os.environ.setdefault("HF_HOME", str(data / "cache" / "hf"))
    os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")
    os.environ.setdefault("HF_HUB_OFFLINE", "1")


def load_models():
    """(separator, aligner bundle, aligner), from the local cache unless downloads are allowed."""
    import torch
    import torchaudio
    from demucs.pretrained import get_model

    hint = ("is not in the local cache. For the first download only, set HF_HUB_OFFLINE=0 "
            "(docs/research/audio.md)")
    offline = os.environ["HF_HUB_OFFLINE"] != "0"
    # torch.hub has no offline switch, so look for the file ourselves.
    if offline and not (Path(torch.hub.get_dir()) / "checkpoints" / ALIGNER_WEIGHTS).is_file():
        sys.exit(f"the wav2vec2 weights file {ALIGNER_WEIGHTS} {hint}")
    try:
        # "hf://" stops demucs from falling back to a download from its old server.
        separator = get_model("hf://htdemucs")
    except Exception as error:
        sys.exit(f"htdemucs {hint}. Error: {type(error).__name__}")
    bundle = torchaudio.pipelines.WAV2VEC2_ASR_LARGE_LV60K_960H
    return separator, bundle, bundle.get_model()


def run(song):
    folder, lines = load_song(song, required_cmu=True)
    audio_path = folder / "song.wav"
    if not audio_path.exists():
        sys.exit("song.wav is missing: export it from Audacity (docs/research/audio.md)")
    out = out_dir(song)
    out.mkdir(parents=True, exist_ok=True)
    (out / "inputs.json").unlink(missing_ok=True)  # written again only when the run finishes
    hashes = input_hashes(folder)
    offline_env(data_dir())

    import soundfile
    import torch
    import torchaudio
    import torchcrepe
    from demucs.apply import apply_model

    separator, bundle, model = load_models()
    device = "cuda" if torch.cuda.is_available() else "cpu"

    # 1. Separate vocals from backing.
    samples, rate = soundfile.read(audio_path, dtype="float32", always_2d=True)
    mix = torch.from_numpy(samples.T)
    mix = mix.repeat(2, 1) if mix.shape[0] == 1 else mix[:2]
    mix = torchaudio.functional.resample(mix, rate, separator.samplerate)
    mean, std = mix.mean(), mix.mean(0).std()
    stems = apply_model(separator, ((mix - mean) / std)[None], device=device, split=True)[0]
    stems = stems.cpu() * std + mean
    vocals = stems[separator.sources.index("vocals")]
    backing = stems.sum(0) - vocals
    for filename, stem in (("vocals.wav", vocals), ("backing.wav", backing)):
        soundfile.write(out / filename, stem.clamp(-1, 1).T.numpy(), separator.samplerate)
    mono = torchaudio.functional.resample(vocals.mean(0), separator.samplerate, SR)
    del separator, stems
    torch.cuda.empty_cache()

    # 2. Letter probabilities every 20 ms, in 30 s windows with 2 s of context.
    model = model.to(device).eval()
    labels = bundle.get_labels()
    index = {c: i for i, c in enumerate(labels)}
    core, context = 30 * SR, 2 * SR
    padded = torch.nn.functional.pad(mono, (context, context + FRAME))
    pieces = []
    with torch.inference_mode():
        for start in range(0, len(mono), core):
            chunk = padded[start:start + core + 2 * context + FRAME]
            logits, _ = model(chunk[None].to(device))
            keep = min(core, len(mono) - start) // FRAME
            pieces.append(logits[0, context // FRAME:context // FRAME + keep].cpu())
    emission = torch.log_softmax(torch.cat(pieces), dim=-1)
    del model
    torch.cuda.empty_cache()

    # 3. Forced alignment of the printed words.
    words = [(ln, w) for ln in lines for w in ln["words"] if w["text"]]
    targets, first = [], []
    for _, word in words:
        if targets:
            targets.append(index["|"])
        first.append(len(targets))
        targets += [index[c] for c in word["text"]]
    path, scores = torchaudio.functional.forced_align(
        emission[None], torch.tensor([targets]), blank=0)
    spans = torchaudio.functional.merge_tokens(path[0], scores[0].exp(), blank=0)
    if len(spans) != len(targets):
        sys.exit(f"alignment failed: {len(spans)} spans for {len(targets)} characters")
    seconds = FRAME / SR
    syllables, word_spans, line_scores = [], [], {}
    for (ln, word), offset in zip(words, first, strict=True):
        own = spans[offset:offset + len(word["text"])]
        word_spans.append((own[0].start * seconds, own[-1].end * seconds))
        line_scores.setdefault(ln["no"], []).extend(s.score for s in own)
        bounds = [*word["starts"], len(own)]
        for number, (a, b) in enumerate(zip(bounds, bounds[1:], strict=False), 1):
            syllables.append(((ln["no"], word["no"], number),
                              own[a].start * seconds, own[b - 1].end * seconds))
    rows = [f"{on:.3f}\t{off:.3f}\t{name_of(key)}" for key, on, off in syllables]
    (out / "pred.txt").write_text("\n".join(rows) + "\n", encoding="utf-8")

    # 4. Do the printed repeats match the audio? Free decoding stays in memory.
    best = torch.unique_consecutive(emission.argmax(-1)).tolist()
    heard = "".join(labels[i] for i in best if i != 0)
    wrong, unchecked = repeat_report(lines, heard)
    report = ["REPEAT CHECK (line numbers of lyrics.txt)"]
    for numbers, printed, count in wrong:
        why = "not recognised, cannot judge" if count == 0 else (
            "SUNG MORE OFTEN THAN PRINTED" if count > printed else "heard fewer than printed")
        report.append(f"lines {numbers}: printed {printed}, heard {count}: {why}")
    report.append(f"mismatching line groups: {len(wrong)}; too short to check: {unchecked}")
    window = SR // 2
    rms = [float(mono[i:i + window].pow(2).mean().sqrt()) for i in range(0, len(mono), window)]
    floor = 0.1 * float(torch.tensor(rms).quantile(0.95))
    for start, end in uncovered_spans([r > floor for r in rms], word_spans, window / SR):
        report.append(f"vocal sound with no printed word: {start:.1f}-{end:.1f} s")
    weakest = sorted(line_scores, key=lambda n: statistics.mean(line_scores[n]))[:5]
    for number in weakest:
        report.append(f"low confidence: line {number}, "
                      f"mean score {statistics.mean(line_scores[number]):.2f}")

    # 5. Pitch: median over voiced frames from each onset to the next.
    f0, voiced = torchcrepe.predict(
        mono[None], SR, hop_length=160, fmin=50, fmax=1000, model="full",
        batch_size=512, device=device, return_periodicity=True)
    f0, voiced = f0[0].cpu(), voiced[0].cpu()
    rows = ["id,onset_s,midi,voiced_share"]
    for i, (key, onset, offset) in enumerate(syllables):
        end = syllables[i + 1][1] if i + 1 < len(syllables) else offset
        end = max(min(end, offset + 2.0), onset + 0.05)
        a, b = int(onset * 100), int(end * 100) + 1
        good = f0[a:b][voiced[a:b] > 0.5]
        midi = f"{69 + 12 * float(torch.log2(good.median() / 440)):.1f}" if len(good) else ""
        share = len(good) / max(1, len(f0[a:b]))
        rows.append(f"{name_of(key)},{onset:.3f},{midi},{share:.2f}")
    (out / "pitch.csv").write_text("\n".join(rows) + "\n", encoding="utf-8")

    (out / "report.txt").write_text("\n".join(report) + "\n", encoding="utf-8")
    (out / "inputs.json").write_text(json.dumps(hashes), encoding="utf-8")
    print("\n".join(report))
    print(f"wrote {len(syllables)} syllable onsets to {out / 'pred.txt'}")


def compare(song):
    folder, lines = load_song(song, required_cmu=True)
    verify_inputs(folder, out_dir(song), required=True)
    truth, sections, changed = load_truth(folder, lines, need_suggested=True)
    pred = read_pred(out_dir(song) / "pred.txt")
    print(f"labels without a prediction: {[name_of(k) for k in truth if k not in pred]}")
    print("Labels are corrected suggestions, so these errors are optimistic.")
    print("| section | n | changed by user | median ms | p90 ms | median signed ms (+ = late) "
          "| over limit | result |")
    print("|---|---|---|---|---|---|---|---|")
    for section, n, median, high, signed, over in error_table(truth, pred, sections):
        moved = sum(
            k in pred and section in ("ALL", sections[k]) for k in changed)
        result = "pass" if median <= LIMIT_MS else "FAIL"
        print(f"| {section} | {n} | {moved} | {median:.0f} | {high:.0f} | {signed:+.0f} "
              f"| {over} | {result} |")


def selftest():
    """Invented text and made-up numbers."""
    assert letters("Don’t,") == "DON'T"
    assert syllable_starts("TABLE", 2) == [0, 3]
    assert syllable_starts("MOTHER", 2) == [0, 2]
    assert syllable_starts("GOING", 2) == [0, 2]
    assert syllable_starts("MADE", 1) == [0]
    assert len(syllable_starts("RHYTHM", 2)) == 2
    cmu = {"fire": [["F", "AY1", "ER0"]]}
    assert syllable_count("FIRE", cmu) == 2 and syllable_count("MADE", {}) == 1

    text = "[Verse 1]\npurple tractors hum - softly\n\n[Chorus]\nseven lanterns over water\n"
    lines = parse_lyrics(text, {})
    assert [ln["no"] for ln in lines] == [2, 5]
    assert [ln["section"] for ln in lines] == ["1:verse", "2:chorus"]
    assert [w["no"] for w in lines[0]["words"]] == [1, 2, 3, 4]  # lone dash not counted
    assert [ln["section"] for ln in parse_lyrics("a b\nc\n\nd", {})] == [
        "1:unnamed", "1:unnamed", "2:unnamed"]
    ids = syllable_ids(lines)
    assert (2, 1, 2) in ids and ids[(5, 1, 1)] == "2:chorus"

    labels, bad = parse_labels(
        "2,5\t2,5\tpurple 2/2 ?\n\\\t100\t900\n1.0\t1.0\tPurple 1/2\n"
        "3\t3\t2.1\nx\ty\tz 1/1\n4\t4\tzz 3/2\n")
    assert [(x["row"], x["word"], x["n"], x["doubt"]) for x in labels] == [
        (3, "PURPLE", 1, False), (1, "PURPLE", 2, True)] and bad == [4, 5, 6]

    def made(*items):
        return parse_labels("".join(f"{t}\t{t}\t{text}\n" for t, text in items))[0]

    def ids_of(found, ref=None, syls=None):
        return [(x["row"], s["id"]) for x, s in match_labels(found, syls or twice, ref or {})]

    twice = lyric_syllables(parse_lyrics("don't go-go\ndon't go", {}))
    assert [s["id"] for s in twice] == [(1, 1, 1), (1, 2, 1), (1, 3, 1), (2, 1, 1), (2, 2, 1)]
    # A subset from the second line: times pick the repeat, otherwise the earliest wins.
    late = made((10.1, "Don’t 1/1"), (11.0, "go 1/1"))
    times = {(1, 1, 1): 1.0, (1, 2, 1): 2.0, (1, 3, 1): 3.0, (2, 1, 1): 10.0, (2, 2, 1): 11.0}
    assert ids_of(late, times) == [(1, (2, 1, 1)), (2, (2, 2, 1))]
    assert ids_of(late) == [(1, (1, 1, 1)), (2, (1, 2, 1))]
    # A deleted label and an added one do not shift the others.
    edited = made((1.0, "don't 1/1"), (1.5, "extra 1/1"), (3.0, "go 1/1"))
    assert ids_of(edited, times) == [(1, (1, 1, 1)), (3, (1, 3, 1))]
    # Another split: only the first syllable is compared, and both are reported.
    other = made((1.0, "go 1/2"), (1.2, "go 2/2"))
    assert ids_of(other) == [(1, (1, 2, 1))] and split_differs(other, twice) == [1, 2]

    # Too far from every suggested time: not matched, and reported.
    stray = made((1.0, "don't 1/1"), (6.0, "go 1/1"))
    assert ids_of(stray, times) == [(1, (1, 1, 1))]
    assert too_far_rows(stray, twice, times) == [2] and too_far_rows(stray, twice, {}) == []
    # A syllable without a suggested time may lie anywhere between its neighbours.
    gap = {(1, 1, 1): 1.0, (1, 3, 1): 9.0}
    assert ids_of(made((5.0, "go 1/1")), gap) == [(1, (1, 2, 1))]

    # Predictions are refused once lyrics.txt or song.wav changed; compare needs suggestions.
    def refused(call):
        try:
            call()
        except SystemExit:
            return True
        return False

    with tempfile.TemporaryDirectory() as tmp:
        folder, out = Path(tmp), Path(tmp) / "out"
        out.mkdir()
        (folder / "lyrics.txt").write_text("purple", encoding="utf-8")
        (folder / "song.wav").write_bytes(b"one")
        assert refused(lambda: verify_inputs(folder, out, required=True))
        verify_inputs(folder, out, required=False)
        (out / "inputs.json").write_text(json.dumps(input_hashes(folder)), encoding="utf-8")
        verify_inputs(folder, out, required=True)
        for name in ("lyrics.txt", "song.wav"):
            before = (folder / name).read_bytes()
            (folder / name).write_bytes(before + b"x")
            assert refused(lambda: verify_inputs(folder, out, required=False))
            (folder / name).write_bytes(before)
        (folder / "labels.txt").write_text("1\t1\tpurple 1/1\n", encoding="utf-8")
        assert refused(lambda: load_truth(folder, lines, need_suggested=True))

    suggested = made((1.0, "don't 1/1 ?"), (2.0, "go 1/1"), (3.0, "go 1/1"))
    fixed = made((1.0, "don't 1/1"), (2.3, "go 1/1"), (3.0, "go 1/1"), (4.0, "go 1/1"))
    assert unchanged_rows(fixed, suggested) == {1, 3}

    onsets = {(2, 1, 1): 1.0, (2, 1, 2): 2.5, (5, 1, 1): 3.0}
    table = error_table(onsets, {(2, 1, 1): 1.1, (2, 1, 2): 2.2, (5, 1, 1): 3.05}, ids)
    assert [(r[0], r[1], round(r[2]), r[5]) for r in table] == [
        ("1:verse", 2, 200, 1), ("2:chorus", 1, 50, 0), ("ALL", 3, 100, 1)]

    # A chorus printed once but sung three times must be reported.
    song = parse_lyrics("purple tractors hum softly\nseven lanterns over water", {})
    verse, chorus = "PURPLETRACTORSHUMSOFTLY", "SEVEN|LANTERNS|OVER|WATER|"
    noisy = "SEVENLANTENSOVRWATER"
    assert repeat_report(song, verse + chorus + noisy + chorus) == ([([2], 1, 3)], [])
    assert repeat_report(song, verse + chorus) == ([], [])
    assert repeat_report(song, chorus) == ([([1], 1, 0)], [])
    assert repeat_report(parse_lyrics("oh no", {}), "OHNO") == ([], [1])

    active = [True] * 40
    assert uncovered_spans(active, [(0.0, 5.0), (14.0, 20.0)], 0.5) == [(6.5, 13.0)]
    assert uncovered_spans(active, [(0.0, 20.0)], 0.5) == []
    print("selftest passed")


if __name__ == "__main__":
    commands = {"check": check, "run": run, "compare": compare}
    if sys.argv[1:] == ["selftest"]:
        selftest()
    elif len(sys.argv) == 3 and sys.argv[1] in commands:
        commands[sys.argv[1]](sys.argv[2])
    else:
        sys.exit(__doc__)
