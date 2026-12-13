# Ethogram presets

A preset is a behaviour list from the literature that the new program offers
behind an animal logo as a starting point. The scorer may change everything
afterwards; the preset only saves the typing and names a source.

## The file

One JSON file per preset in `src/gamethogram/resources/presets/`, named after
its logo (`deer.json` belongs to `assets/logo/gamethogram_deer.svg`).

```json
{
  "format": "gamethogram-preset",
  "version": 1,
  "name": "Red deer: accelerometer prototypes",
  "logo": "deer",
  "species": "Cervus elaphus",
  "sources": [{"citation": "Author A, Author B. Title. Journal 2026;1:1-2.", "doi": ""}],
  "notes": "How far the definitions were checked, and what the list leaves out.",
  "animals": ["Deer"],
  "behaviours": [
    {"name": "Quiescent", "group": "inactive", "kind": "state",
     "definition": "Lying still; head and ears do not move.", "colour": "#66ddcc"}
  ]
}
```

- `animals`: the names of the animals the list applies to. The same
  behaviours are scored for each of them (the fly preset has `MaleLeft` and
  `MaleRight`).
- `kind`: `state` for a behaviour that lasts, `event` for a moment.
- `group`: a heading only; it orders the buttons.
- `colour`: `#rrggbb`, lower case. Behaviour colours come from the Wong
  palette unless the source paper has its own.
- `definition`: quoted or shortened from the source. An empty definition is
  allowed only when `notes` says where the definitions are.
- Names in the file are the ones from the paper. No collaborator, site or
  animal names that are not part of a citation.

`gamethogram.presets.load_preset` reads a file and refuses a wrong one with
its name and the field that is wrong.

## Adding a preset: three places

1. The JSON file in `src/gamethogram/resources/presets/<logo>.json`.
2. The logo `assets/logo/gamethogram_<logo>.svg`: the controller group of an
   existing file with the animal group replaced, same viewBox. (The present
   files were traced from pictures with a lab-internal tool, outside the
   repository.)
3. The table in `README.md`.

`tests/test_presets.py` checks every file: it loads, its logo exists, every
source has a citation, names are unique and colours are valid.
