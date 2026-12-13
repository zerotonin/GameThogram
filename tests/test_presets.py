# ╔══════════════════════════════════════════════════════════════════╗
# ║  GameThogram — test_presets                                      ║
# ║  « every bundled ethogram loads, has sources and a logo »        ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Also: a broken preset is refused with its file name and the     ║
# ║  field that is wrong.                                            ║
# ╚══════════════════════════════════════════════════════════════════╝
"""The bundled presets are complete, and broken ones are named."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from gamethogram.presets import KINDS, PresetError, list_presets, load_preset

LOGOS = Path(__file__).resolve().parents[1] / "assets" / "logo"
PRESETS = list_presets()
LEAST_PRESETS = 10


def test_the_bundled_presets_are_found() -> None:
    assert len(PRESETS) >= LEAST_PRESETS


@pytest.mark.parametrize("path", PRESETS, ids=lambda path: path.stem)
def test_bundled_preset_is_complete(path: Path) -> None:
    preset = load_preset(path)
    assert preset.name and preset.species and preset.notes
    assert path.stem == preset.logo, "the file is named after its logo"
    assert (LOGOS / f"gamethogram_{preset.logo}.svg").is_file()
    assert all(source.citation for source in preset.sources)
    assert all(behaviour.kind in KINDS for behaviour in preset.behaviours)
    assert all(behaviour.group for behaviour in preset.behaviours)
    without_definition = [b.name for b in preset.behaviours if not b.definition]
    if without_definition:
        assert "definition" in preset.notes, f"{without_definition} without a definition"


@pytest.fixture
def good() -> dict:
    return json.loads((PRESETS[0]).read_text(encoding="utf-8"))


def write(folder: Path, data: dict) -> Path:
    path = folder / "broken.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def test_missing_field_is_named(tmp_path: Path, good: dict) -> None:
    del good["species"]
    with pytest.raises(PresetError, match=r"broken\.json: missing field\(s\) species"):
        load_preset(write(tmp_path, good))


def test_wrong_format_is_refused(tmp_path: Path, good: dict) -> None:
    good["format"] = "something-else"
    with pytest.raises(PresetError, match="not a gamethogram-preset file"):
        load_preset(write(tmp_path, good))


def test_duplicate_behaviour_is_named(tmp_path: Path, good: dict) -> None:
    good["behaviours"].append(dict(good["behaviours"][0]))
    name = good["behaviours"][0]["name"]
    with pytest.raises(PresetError, match=f"'{name}' appears twice in 'behaviours'"):
        load_preset(write(tmp_path, good))


def test_bad_colour_is_named(tmp_path: Path, good: dict) -> None:
    good["behaviours"][0]["colour"] = "red"
    with pytest.raises(PresetError, match="has colour 'red'"):
        load_preset(write(tmp_path, good))


def test_bad_kind_is_named(tmp_path: Path, good: dict) -> None:
    good["behaviours"][0]["kind"] = "sometimes"
    with pytest.raises(PresetError, match="has kind 'sometimes'"):
        load_preset(write(tmp_path, good))


def test_empty_sources_are_refused(tmp_path: Path, good: dict) -> None:
    good["sources"] = []
    with pytest.raises(PresetError, match="'sources' is empty"):
        load_preset(write(tmp_path, good))


def test_not_json_is_refused(tmp_path: Path) -> None:
    path = tmp_path / "broken.json"
    path.write_text("<html>not a preset</html>", encoding="utf-8")
    with pytest.raises(PresetError, match=r"broken\.json: cannot be read as JSON"):
        load_preset(path)
