"""A second translator plugs in by name (ydk:test:translator/pluggable.unit).

The dummy translator exists only here. Case unknown_name is
test_translate_e2e.py::test_unknown_translator_lists_the_names.
"""

import ast
import json
from importlib.util import resolve_name
from pathlib import Path

import pytest
from test_pipeline import FOUR, PRESET, StubPhonology, StubSoft
from test_translate_e2e import DAY, HOUSE, stubs, translate  # noqa: F401

import vocalign
from vocalign.song import Draft, Song, Voice
from vocalign.translate import run_section
from vocalign.translator import (
    DraftBatch,
    Effort,
    SectionRequest,
    TaggedDraft,
    get_translator,
    register,
    registry,
)


class Dummy:
    """Fixed invented drafts and repairs."""

    name = "dummy"

    def __init__(self, draft_word: str, repair: str) -> None:
        """Every drafted line is draft_word; every repair is repair."""
        self.draft_word = draft_word
        self.repair = repair

    def write_drafts(
        self, request: SectionRequest, count: int, base_seed: int
    ) -> DraftBatch:
        """One draft, whatever count asks for."""
        lines = {
            line.line_id: self.draft_word
            for line in request.lines
            if line.locked_hebrew is None
        }
        draft = Draft(format_version=1, lines=lines)
        return DraftBatch(
            drafts=(TaggedDraft(index=0, seed=base_seed, draft=draft),),
            requested=count,
            unusable={},
        )

    def repair_line(self, request: SectionRequest, seed: int) -> str | None:
        """The fixed repair."""
        return self.repair


@pytest.fixture(autouse=True)
def clean_registry(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(registry, "_REGISTRY", {})


def test_dummy_swap_through_the_shared_pipeline() -> None:
    song = Song(
        format_version=1,
        title="Invented song",
        voice=Voice(singer="male", addressee="female"),
        register="poetic",
        sections=(FOUR,),
    )
    # FOUR's lines have 3 slots: two letters fail, three pass on repair.
    register(Dummy("אב", "אבג"))

    log = run_section(
        song,
        "s",
        get_translator("dummy"),
        StubSoft(),
        StubPhonology(),
        PRESET,
        Effort(drafts=1),
    )

    assert log.drafts.usable == 1
    assert log.repair_rescued == 4
    assert [o.picked.hebrew for o in log.lines if o.picked] == ["אבג"] * 4


@pytest.mark.usefixtures("stubs")
@pytest.mark.parametrize("name", ["dummy", "local-5a"])
def test_dummy_swap_by_name_on_the_command_line(name: str, tmp_path: Path) -> None:
    dummy = Dummy(HOUSE, DAY)
    dummy.name = name
    register(dummy)
    out = tmp_path / "run"

    assert translate(out, "--translator", name) == 0

    run_log = json.loads((out / "run-log.json").read_text(encoding="utf-8"))
    assert run_log["translator"] == name
    draft = json.loads((out / "draft.json").read_text(encoding="utf-8"))
    assert set(draft["lines"].values()) <= {HOUSE, DAY}


# --- import_rule ------------------------------------------------------------


def _imports(package: str) -> set[str]:
    """Every module name the package's sources import, `from` names included."""
    root = Path(vocalign.__file__).parent
    paths = sorted((root / package).rglob("*.py"))
    assert paths, f"no sources in {package}"
    found: set[str] = set()
    for path in paths:
        parent = ".".join(("vocalign", *path.relative_to(root).parent.parts))
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Import):
                found.update(alias.name for alias in node.names)
            elif isinstance(node, ast.ImportFrom):
                base = resolve_name("." * node.level + (node.module or ""), parent)
                found.add(base)
                found.update(f"{base}.{alias.name}" for alias in node.names)
    return found


@pytest.mark.parametrize(
    ("package", "forbidden"),
    [
        ("scorer", ("translator",)),
        ("softscore", ("translator",)),
        ("picker", ("translator",)),
        ("translator", ("scorer", "softscore", "picker", "translate")),
    ],
)
def test_import_rule(package: str, forbidden: tuple[str, ...]) -> None:
    banned = {f"vocalign.{name}" for name in forbidden}
    assert not {
        module
        for module in _imports(package)
        if ".".join(module.split(".")[:2]) in banned
    }
