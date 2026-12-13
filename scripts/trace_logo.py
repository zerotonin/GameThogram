# ╔══════════════════════════════════════════════════════════════════╗
# ║  GameThogram — trace_logo                                        ║
# ║  « one controller, ten animals, one SVG with layers »            ║
# ╠══════════════════════════════════════════════════════════════════╣
# ║  Traces the generated logo pictures into SVG. The controller,    ║
# ║  the Python mark and the three buttons come from one reference   ║
# ║  picture, so every logo shares the same left half; each animal   ║
# ║  is its own layer, blended into the shared outline at a seam.    ║
# ║  Run by hand; the SVGs in assets/logo are the tracked result.    ║
# ╚══════════════════════════════════════════════════════════════════╝
"""Trace the GameThogram logos: one shared left half, one layer per animal.

Usage: python scripts/trace_logo.py SOURCE_FOLDER assets/logo

Needs ``numpy``, ``pillow`` and ``vtracer`` (not part of the package).
The source folder holds the generated pictures named in SOURCES. Writes
``gamethogram_logo_master.svg`` with Inkscape layers (one animal visible)
and one ``gamethogram_<animal>.svg`` per animal.
"""

from __future__ import annotations

import re
import sys
import tempfile
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import vtracer
from PIL import Image

# ┌────────────────────────────────────────────────────────────┐
# │ Geometry and colours  « measured on the 2048 px pictures » │
# └────────────────────────────────────────────────────────────┘
ORANGE = "#fa5b33"
WHITE = "#ffffff"
DARK = "#171a20"
SIZE = 2048
CUT = 900  # seam column: right of it the shared outline fades into the animal's
BAND = 60  # width of the fade
SEAM_SLACK = 2  # columns of overlap between the shared and the animal piece
BUTTON_BOX = (1090, 830, 1280, 1090)  # x0, y0, x1, y1 around the three white buttons
MARGIN = 40
HALF = 0.5
CANVAS_FRACTION = 0.9  # a traced shape wider than this is the white canvas itself
REFERENCE = "deer"
SOURCES = {
    "frog": "Gemini_Generated_Image_d6rn4d6rn4d6rn4d.jpeg",
    "fish": "Gemini_Generated_Image_d6rn4d6rn4d6rn4d (1).jpeg",
    "ant": "Gemini_Generated_Image_d6rn4d6rn4d6rn4d (2).jpeg",
    "cuttlefish": "Gemini_Generated_Image_d6rn4d6rn4d6rn4d (3).jpeg",
    "goat": "Gemini_Generated_Image_d6rn4d6rn4d6rn4d (4).jpeg",
    "deer": "Gemini_Generated_Image_d6rn4d6rn4d6rn4d (5).jpeg",
    "fly": "Gemini_Generated_Image_fqmjhsfqmjhsfqmj.jpeg",
    "pig": "Gemini_Generated_Image_fqmjhsfqmjhsfqmj (1).jpeg",
    "cow": "Gemini_Generated_Image_fqmjhsfqmjhsfqmj (2).jpeg",
    "seal": (
        "0_tonin_a_flat_logo_for_a_ethologicl_scoring_program_Python_c"
        "_6bda68c0-af26-4a1b-8784-242007afb216_1.png"
    ),
}
ORANGE_RULE = {"red_min": 150, "green_max": 140, "blue_max": 110}
WHITE_MIN = 200
TRACE_SETTINGS = {
    "mode": "spline",
    "filter_speckle": 8,
    "corner_threshold": 60,
    "length_threshold": 3.5,
    "splice_threshold": 45,
    "path_precision": 2,
}
SVG_NS = "http://www.w3.org/2000/svg"
INKSCAPE_NS = "http://www.inkscape.org/namespaces/inkscape"

Mask = np.ndarray
Paths = list[str]


@dataclass
class Logo:
    """Traced pieces: the shared ones and one orange and one white set per animal."""

    controller: Paths
    buttons: Paths
    animals: dict[str, tuple[Paths, Paths]] = field(default_factory=dict)
    extent: list[int] = field(default_factory=lambda: [SIZE, SIZE, 0, 0])

    def view_box(self) -> tuple[int, int, int, int]:
        x0, y0, x1, y1 = self.extent
        return x0 - MARGIN, y0 - MARGIN, x1 + MARGIN, y1 + MARGIN

    def widen(self, mask: Mask) -> None:
        ys, xs = np.nonzero(mask)
        self.extent = [
            min(self.extent[0], int(xs.min())),
            min(self.extent[1], int(ys.min())),
            max(self.extent[2], int(xs.max())),
            max(self.extent[3], int(ys.max())),
        ]


# ─────────────────────────────────────────────────────────────────
#  Pictures to masks
# ─────────────────────────────────────────────────────────────────
def read_masks(path: Path) -> tuple[Mask, Mask]:
    """Return the orange and the white pixels of a picture, at SIZE."""
    image = Image.open(path).convert("RGB")
    if image.size != (SIZE, SIZE):
        image = image.resize((SIZE, SIZE), Image.LANCZOS)
    rgb = np.asarray(image).astype(int)
    red, green, blue = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    orange = (
        (red > ORANGE_RULE["red_min"])
        & (green < ORANGE_RULE["green_max"])
        & (blue < ORANGE_RULE["blue_max"])
    )
    white = (red > WHITE_MIN) & (green > WHITE_MIN) & (blue > WHITE_MIN)
    return orange, white


def box_mask(box: tuple[int, int, int, int]) -> Mask:
    mask = np.zeros((SIZE, SIZE), bool)
    mask[box[1] : box[3], box[0] : box[2]] = True
    return mask


def blend(reference: Mask, animal: Mask) -> Mask:
    """The right piece: the shared outline fades into the animal's over BAND columns."""
    x = np.arange(SIZE)[None, :]
    alpha = np.clip((x - CUT) / BAND, 0, 1)
    mixed = alpha * animal + (1 - alpha) * reference
    out = mixed > HALF
    out[:, : CUT - SEAM_SLACK] = False
    return out


# ─────────────────────────────────────────────────────────────────
#  Masks to path data
# ─────────────────────────────────────────────────────────────────
def trace(mask: Mask) -> Paths:
    """Return the path data of the mask's shapes (vtracer, spline mode)."""
    if not mask.any():
        return []
    with tempfile.TemporaryDirectory() as folder:
        png, svg = Path(folder) / "mask.png", Path(folder) / "mask.svg"
        Image.fromarray(np.where(mask, 0, 255).astype(np.uint8)).save(png)
        settings = vtracer.Config()
        for key, value in TRACE_SETTINGS.items():
            setattr(settings, key, value)
        vtracer.convert_file(str(png), str(svg), settings)
        return shape_paths(ET.parse(svg))


def shape_paths(tree: ET.ElementTree) -> Paths:
    """The path data of every shape but the canvas; refuses moved shapes."""
    paths = []
    for element in tree.iter(f"{{{SVG_NS}}}path"):
        data = element.get("d", "")
        transform = element.get("transform", "")
        moved = re.match(r"translate\(([-\d.]+),([-\d.]+)\)", transform)
        if moved and (float(moved[1]) or float(moved[2])):
            raise SystemExit(f"unexpected transform {transform}")
        xs = [float(v) for v in re.findall(r"-?\d+(?:\.\d+)?", data)][0::2]
        if max(xs) - min(xs) > CANVAS_FRACTION * SIZE:
            continue
        paths.append(data)
    return paths


# ─────────────────────────────────────────────────────────────────
#  Building the logo
# ─────────────────────────────────────────────────────────────────
def build(source: Path) -> Logo:
    reference_orange, reference_white = read_masks(source / SOURCES[REFERENCE])
    reference = reference_orange | reference_white
    controller = reference.copy()
    controller[:, CUT + SEAM_SLACK :] = False
    python_mark = reference_white.copy()
    python_mark[:, CUT:] = False
    buttons = reference_white & box_mask(BUTTON_BOX)
    logo = Logo(trace(controller), trace(python_mark | buttons))
    logo.widen(controller)
    for name, file in SOURCES.items():
        orange, white = read_masks(source / file)
        body = blend(reference, orange | buttons)  # the buttons come from the shared layer
        detail = white & ~box_mask(BUTTON_BOX)
        detail[:, :CUT] = False
        logo.animals[name] = (trace(body), trace(detail))
        logo.widen(body)
        print(f"{name}: {len(logo.animals[name][0])} shapes, {len(logo.animals[name][1])} white")
    return logo


# ─────────────────────────────────────────────────────────────────
#  Writing SVG
# ─────────────────────────────────────────────────────────────────
def svg_paths(paths: Paths, fill: str) -> str:
    return "".join(f'    <path fill="{fill}" d="{d}"/>\n' for d in paths)


def layer(label: str, body: str, visible: bool = True) -> str:
    """An Inkscape layer; its id is the label without spaces or punctuation."""
    layer_id = re.sub(r"[^a-z0-9]+", "-", label.lower()).strip("-")
    style = "" if visible else ' style="display:none"'
    return (
        f'  <g inkscape:groupmode="layer" inkscape:label="{label}" id="{layer_id}"{style}>\n'
        f"{body}  </g>\n"
    )


def svg_head(logo: Logo) -> str:
    x0, y0, x1, y1 = logo.view_box()
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        f'<svg xmlns="{SVG_NS}" xmlns:inkscape="{INKSCAPE_NS}" '
        f'viewBox="{x0} {y0} {x1 - x0} {y1 - y0}" width="{x1 - x0}" height="{y1 - y0}">\n'
    )


def animal_body(logo: Logo, name: str) -> str:
    body, detail = logo.animals[name]
    return svg_paths(body, ORANGE) + svg_paths(detail, WHITE)


def write_master(logo: Logo, out: Path) -> None:
    x0, y0, x1, y1 = logo.view_box()
    background = (
        f'    <rect x="{x0}" y="{y0}" width="{x1 - x0}" height="{y1 - y0}" fill="{DARK}"/>\n'
    )
    text = svg_head(logo)
    text += layer("background", background)
    text += layer("controller (shared)", svg_paths(logo.controller, ORANGE))
    for name in logo.animals:
        text += layer(f"animal: {name}", animal_body(logo, name), visible=name == REFERENCE)
    text += layer("buttons and Python (shared)", svg_paths(logo.buttons, WHITE))
    text += "</svg>\n"
    (out / "gamethogram_logo_master.svg").write_text(text, encoding="utf-8")


def write_single(logo: Logo, name: str, out: Path) -> None:
    text = svg_head(logo)
    text += f'  <g id="controller">\n{svg_paths(logo.controller, ORANGE)}  </g>\n'
    text += f'  <g id="animal-{name}">\n{animal_body(logo, name)}  </g>\n'
    text += f'  <g id="buttons">\n{svg_paths(logo.buttons, WHITE)}  </g>\n</svg>\n'
    (out / f"gamethogram_{name}.svg").write_text(text, encoding="utf-8")


def main(argv: list[str]) -> None:
    if len(argv) != 2:  # noqa: PLR2004 - the two arguments of the usage line
        raise SystemExit(__doc__)
    source, out = Path(argv[0]), Path(argv[1])
    out.mkdir(parents=True, exist_ok=True)
    logo = build(source)
    write_master(logo, out)
    for name in logo.animals:
        write_single(logo, name, out)
    x0, y0, x1, y1 = logo.view_box()
    print(f"viewBox {x0} {y0} {x1 - x0} {y1 - y0}")


if __name__ == "__main__":
    main(sys.argv[1:])
