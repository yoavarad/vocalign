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
