"""THROWAWAY SPIKE (step 0, task 5): word onset error on the English JamendoLyrics songs.

    python jamendo.py selftest     made-up numbers, needs no packages or models
    python jamendo.py run          all songs, separated vocals and unseparated mix
    python jamendo.py summary      print the numbers again from the finished run

Separation, alignment and pitch are evaluate.py's own `run`, unchanged. Each annotated
word is written as one lyrics line, so line number = annotation row. The "mix" mode
replaces only the separator (vocals = the input) and skips pitch.
Output goes to data/spikes/audio/jamendo/ and never holds lyric words.
"""
import contextlib
import csv
import io
import json
import statistics
import subprocess
import sys
import time

import evaluate

MODES = ("separated", "mix")


def stats(errors_ms):
    """Numbers over signed errors (+ = late)."""
    size = [abs(e) for e in errors_ms]
    return {"n": len(size), "median": statistics.median(size), "p90": evaluate.p90(size),
            "in150": 100 * sum(s <= 150 for s in size) / len(size),
            "in300": 100 * sum(s <= 300 for s in size) / len(size),
            "over1s": sum(s > 1000 for s in size), "signed": statistics.median(errors_ms)}


def gpu_used_mib():
    out = subprocess.run(
        ["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"],
        capture_output=True, text=True, check=True).stdout
    return int(out.split()[0])


def english_songs(dataset):
    text = (dataset / "subsets" / "en" / "metadata.jsonl").read_text(encoding="utf-8")
    names = [json.loads(line)["file_name"] for line in text.splitlines() if line.strip()]
    return sorted(name.rsplit("/", 1)[-1].removesuffix(".mp3") for name in names)


def read_song(dataset, song):
    """(word onsets in seconds, words), row for row."""
    path = dataset / "annotations" / "words" / f"{song}.csv"
    with path.open(encoding="utf-8-sig", newline="") as handle:
        onsets = [float(row["word_start"]) for row in csv.DictReader(handle)]
    words = (dataset / "lyrics" / f"{song}.words.txt").read_text(encoding="utf-8-sig").splitlines()
    if len(words) != len(onsets):
        sys.exit(f"{song}: {len(words)} words but {len(onsets)} annotation rows")
    # One word per line must stay one word per line for evaluate.parse_lyrics.
    odd = sum(len(w.split()) > 1 or "-" in w or w.startswith("[") for w in words)
    if odd:
        sys.exit(f"{song}: {odd} word rows would be split or read as a header")
    return onsets, words


def run():
    data = evaluate.data_dir()
    evaluate.offline_env(data)

    import cmudict
    import demucs.apply
    import soundfile
    import torch
    import torchcrepe

    dataset = data / "datasets" / "jamendolyrics"
    root = data / "spikes" / "audio" / "jamendo"
    songs = english_songs(dataset)
    cmu = cmudict.dict()
    while gpu_used_mib() > 1024:
        print("GPU busy (more than 1 GB in use), waiting", flush=True)
        time.sleep(60)
    cuda = torch.cuda.is_available()
    print(f"songs {len(songs)}; device {'cuda' if cuda else 'cpu'}", flush=True)

    real = {"apply": demucs.apply.apply_model, "pitch": torchcrepe.predict,
            "align": evaluate.load_models}
    peaks = {}

    def note_peak(stage):
        if cuda:
            got = (torch.cuda.max_memory_allocated() >> 20, torch.cuda.max_memory_reserved() >> 20)
            peaks[stage] = tuple(map(max, got, peaks.get(stage, (0, 0))))
            torch.cuda.reset_peak_memory_stats()

    def separate(*args, **kwargs):
        stems = real["apply"](*args, **kwargs)
        note_peak("separation")
        return stems

    def keep_mix(model, mix, **_):
        stems = mix.new_zeros((1, len(model.sources), *mix.shape[1:]))
        stems[0, model.sources.index("vocals")] = mix[0]
        return stems

    def pitch(*args, **kwargs):
        note_peak("alignment")
        found = real["pitch"](*args, **kwargs)
        note_peak("pitch")
        return found

    def no_pitch(audio, rate, hop_length, **_):
        note_peak("alignment, unseparated")
        flat = torch.zeros(1, audio.shape[-1] // hop_length + 1)
        return flat + 440, flat

    result = {"modes": {}, "lookup": {}}
    for mode in MODES:
        demucs.apply.apply_model = separate if mode == "separated" else keep_mix
        torchcrepe.predict = pitch if mode == "separated" else no_pitch
        per_song, began = {}, time.time()
        for song in songs:
            onsets, words = read_song(dataset, song)
            folder = root / "inputs" / song
            folder.mkdir(parents=True, exist_ok=True)
            (folder / "lyrics.txt").write_text("\n".join(words) + "\n", encoding="utf-8")
            wav = folder / "song.wav"
            samples, rate = soundfile.read(dataset / "subsets" / "en" / "mp3" / f"{song}.mp3",
                                           dtype="float32", always_2d=True)
            soundfile.write(wav, samples, rate, subtype="FLOAT")
            out = root / mode / song
            vars(evaluate)["out_dir"] = lambda _, out=out: out
            started, error = time.time(), None
            try:
                with contextlib.redirect_stdout(io.StringIO()):
                    evaluate.run(str(folder))  # absolute path, so data/songs is not used
                pred = evaluate.read_pred(out / "pred.txt")
            except (Exception, SystemExit) as problem:
                error, pred = type(problem).__name__, {}
                if cuda:
                    torch.cuda.empty_cache()
            errors = [(pred[(row, 1, 1)] - true) * 1000
                      for row, true in enumerate(onsets, 1) if (row, 1, 1) in pred]
            per_song[song] = {"words": len(onsets), "errors": errors, "failed": error,
                              "seconds": time.time() - started,
                              "audio_s": soundfile.info(wav).duration}
            for name in ("vocals.wav", "backing.wav"):
                (out / name).unlink(missing_ok=True)
            if mode == MODES[-1]:
                wav.unlink()
                (folder / "lyrics.txt").unlink()
            letters = [evaluate.letters(w) for w in words]
            result["lookup"][song] = {
                "no_letters": sum(not w.strip("'") for w in letters),
                "not_in_cmudict": sum(
                    bool(w.strip("'")) and not (cmu.get(w.lower()) or cmu.get(w.lower().strip("'")))
                    for w in letters)}
            print(f"{mode} {song}: words {len(onsets)}, aligned {len(errors)}, "
                  f"{per_song[song]['seconds']:.0f} s" + (f", FAILED {error}" if error else ""),
                  flush=True)
        result["modes"][mode] = {"songs": per_song, "seconds": time.time() - began}
    result["peak_mib_allocated_reserved"] = peaks
    result["gpu"] = torch.cuda.get_device_name() if cuda else None
    (root / "results.json").write_text(json.dumps(result), encoding="utf-8")
    summary()


def summary():
    root = evaluate.data_dir() / "spikes" / "audio" / "jamendo"
    result = json.loads((root / "results.json").read_text(encoding="utf-8"))
    head = ("| song | words | not aligned | median ms | p90 ms | within 150 ms % | "
            "within 300 ms % | over 1 s | median signed ms |\n|---|---|---|---|---|---|---|---|---|")

    def row(name, words, errors):
        if not errors:
            return f"| {name} | {words} | {words} | - | - | - | - | - | - |"
        s = stats(errors)
        return (f"| {name} | {words} | {words - s['n']} | {s['median']:.0f} | {s['p90']:.0f} | "
                f"{s['in150']:.1f} | {s['in300']:.1f} | {s['over1s']} | {s['signed']:+.0f} |")

    lines = [f"GPU: {result['gpu']}; peak MiB (allocated, reserved) by stage: "
             f"{result['peak_mib_allocated_reserved']}"]
    for mode, got in result["modes"].items():
        songs = got["songs"]
        lines += ["", f"MODE {mode}: run time {got['seconds']:.0f} s for "
                  f"{sum(s['audio_s'] for s in songs.values()):.0f} s of audio", head]
        lines += [row(name, s["words"], s["errors"]) for name, s in songs.items()]
        lines.append(row("POOLED", sum(s["words"] for s in songs.values()),
                         [e for s in songs.values() for e in s["errors"]]))
        medians = [stats(s["errors"])["median"] for s in songs.values() if s["errors"]]
        lines.append(f"songs with median <= 150 ms: {sum(m <= 150 for m in medians)} of "
                     f"{len(songs)}; median of song medians {statistics.median(medians):.0f} ms; "
                     f"failed songs: {sum(bool(s['failed']) for s in songs.values())}")
    for key in ("no_letters", "not_in_cmudict"):
        lines.append(f"words {key}: {sum(x[key] for x in result['lookup'].values())}")
    (root / "summary.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


def selftest():
    s = stats([-100.0, 0.0, 150.0, 400.0, 2000.0])
    assert (s["n"], s["median"], s["signed"], s["over1s"]) == (5, 150.0, 150.0, 1)
    assert (s["in150"], s["in300"]) == (60.0, 60.0)
    lines = evaluate.parse_lyrics("purple\n...\nlantern\n", {})
    assert [k for k in evaluate.syllable_ids(lines) if k[2] == 1] == [(1, 1, 1), (3, 1, 1)]
    print("selftest passed")


if __name__ == "__main__":
    commands = {"run": run, "summary": summary, "selftest": selftest}
    if len(sys.argv) == 2 and sys.argv[1] in commands:
        commands[sys.argv[1]]()
    else:
        sys.exit(__doc__)
