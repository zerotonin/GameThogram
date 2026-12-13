# ╔══════════════════════════════════════════════════════════════════╗
# ║  GameThogram — presets                                           ║
# ║  « behaviour lists from the literature, one file per animal »    ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Reads the ethogram presets bundled in resources/presets. Each   ║
# ║  preset names its sources; the window offers them behind the     ║
# ║  animal logos as a starting point that the scorer may edit.      ║
# ║  A file that cannot be used is refused with its name and the     ║
# ║  field that is wrong, never with a traceback.                    ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Ethogram presets: load and check the bundled JSON files."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path

PRESET_FOLDER = Path(__file__).parent / "resources" / "presets"
PRESET_FORMAT = "gamethogram-preset"
PRESET_VERSION = 1
KINDS = frozenset({"state", "event"})
COLOUR = re.compile(r"^#[0-9a-f]{6}$")
PRESET_KEYS = (
    "format",
    "version",
    "name",
    "logo",
    "species",
    "sources",
    "notes",
    "animals",
    "behaviours",
)
SOURCE_KEYS = ("citation", "doi")
BEHAVIOUR_KEYS = ("name", "group", "kind", "definition", "colour")


class PresetError(ValueError):
    """A preset file that cannot be used; the message names the file and the field."""


@dataclass(frozen=True)
class Source:
    citation: str
    doi: str


@dataclass(frozen=True)
class Behaviour:
    name: str
    group: str
    kind: str  # "state" lasts, "event" is a moment
    definition: str
    colour: str


@dataclass(frozen=True)
class Preset:
    name: str
    logo: str
    species: str
    sources: tuple[Source, ...]
    notes: str
    animals: tuple[str, ...]
    behaviours: tuple[Behaviour, ...]


def list_presets(folder: Path = PRESET_FOLDER) -> list[Path]:
    """The bundled preset files, in a fixed order."""
    return sorted(folder.glob("*.json"))


def load_preset(path: Path) -> Preset:
    """Read and check one preset file."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise PresetError(f"{path.name}: cannot be read as JSON ({error})") from error
    _check_keys(path, data, PRESET_KEYS)
    if data["format"] != PRESET_FORMAT or data["version"] != PRESET_VERSION:
        raise PresetError(f"{path.name}: not a {PRESET_FORMAT} file of version {PRESET_VERSION}")
    sources = tuple(_source(path, raw) for raw in data["sources"])
    behaviours = tuple(_behaviour(path, raw) for raw in data["behaviours"])
    animals = tuple(str(animal) for animal in data["animals"])
    for field, values in (("sources", sources), ("animals", animals), ("behaviours", behaviours)):
        if not values:
            raise PresetError(f"{path.name}: '{field}' is empty")
    _check_unique(path, [behaviour.name for behaviour in behaviours], "behaviours")
    _check_unique(path, list(animals), "animals")
    return Preset(
        name=str(data["name"]),
        logo=str(data["logo"]),
        species=str(data["species"]),
        sources=sources,
        notes=str(data["notes"]),
        animals=animals,
        behaviours=behaviours,
    )


def _source(path: Path, raw: dict[str, str]) -> Source:
    _check_keys(path, raw, SOURCE_KEYS)
    if not raw["citation"]:
        raise PresetError(f"{path.name}: a source has an empty 'citation'")
    return Source(citation=str(raw["citation"]), doi=str(raw["doi"]))


def _behaviour(path: Path, raw: dict[str, str]) -> Behaviour:
    _check_keys(path, raw, BEHAVIOUR_KEYS)
    name = str(raw["name"])
    if not name:
        raise PresetError(f"{path.name}: a behaviour has an empty 'name'")
    if raw["kind"] not in KINDS:
        raise PresetError(f"{path.name}: '{name}' has kind '{raw['kind']}', not state or event")
    if not COLOUR.match(str(raw["colour"])):
        raise PresetError(f"{path.name}: '{name}' has colour '{raw['colour']}', not '#rrggbb'")
    return Behaviour(
        name=name,
        group=str(raw["group"]),
        kind=str(raw["kind"]),
        definition=str(raw["definition"]),
        colour=str(raw["colour"]),
    )


def _check_keys(path: Path, data: object, keys: tuple[str, ...]) -> None:
    if not isinstance(data, dict):
        raise PresetError(f"{path.name}: expected an object with the fields {', '.join(keys)}")
    missing = [key for key in keys if key not in data]
    if missing:
        raise PresetError(f"{path.name}: missing field(s) {', '.join(missing)}")


def _check_unique(path: Path, names: list[str], field: str) -> None:
    seen: set[str] = set()
    for name in names:
        if name in seen:
            raise PresetError(f"{path.name}: '{name}' appears twice in '{field}'")
        seen.add(name)
