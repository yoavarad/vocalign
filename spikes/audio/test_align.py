import pytest
from align import main


@pytest.mark.parametrize("present", [[], ["song.wav"], ["lyrics.txt"]])
def test_missing_input_stops_early(tmp_path, capsys, present):
    for name in present:
        (tmp_path / name).write_text("x", encoding="utf-8")
    assert main([str(tmp_path)]) == 1
    missing = {"song.wav", "lyrics.txt"} - set(present)
    err = capsys.readouterr().err
    assert all(name in err for name in missing)


def test_lyrics_without_words_stop_before_separation(tmp_path, capsys, monkeypatch):
    def separate(folder):
        raise AssertionError("separation must not start")

    monkeypatch.setattr("align.separate", separate)
    monkeypatch.setattr("align.read_syllables", lambda lyrics: [])
    (tmp_path / "song.wav").write_text("x", encoding="utf-8")
    (tmp_path / "lyrics.txt").write_text("[verse]\n\n[chorus]\n", encoding="utf-8-sig")
    assert main([str(tmp_path)]) == 1
    assert "no words" in capsys.readouterr().err
