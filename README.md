# TactiBench 2.0

The 3D stadium and catalogue UI from TactiBench, kept as the base for the new
project. Everything else (data model, corpus, tooling) is up for rework.

## Run it

```bash
python3 -m venv .venv && ./.venv/bin/pip install -r requirements.txt
./.venv/bin/python -m tactibench validate   # check the corpus
./.venv/bin/python -m pytest tests

pnpm install
pnpm dev        # http://localhost:5173
pnpm test
pnpm build
```

Needs Python 3.11+, Node 22.9+ and pnpm.

## The corpus

One JSON file per pattern in `corpus/entries/`, one per source in
`corpus/sources/`. `tactibench/models.py` is the format; `validate` checks every
file and the links between them.

Things the validator enforces that are easy to get wrong:

- Distances use the unit of the coordinate system: `sb_units` for StatsBomb's
  120x80 pitch, `metres` for tracking. StatsBomb units are not metres.
- Every threshold has to show up by name in a `query.logic` condition.
- `query.logic` is the query as data (steps, conditions, what it returns). The
  PitchQL text sits next to it and can be rewritten when the syntax changes.
- A Tier A query can't mention the provider flag it's scored against.
- Each phrasing says where it came from: `cited`, `written` or `llm_assisted`.
  Before an entry is `reviewed`, every non-cited phrasing needs an `audit`
  saying someone checked it means the same as the definition.

After changing the models, regenerate the schema and the UI types:

```bash
./.venv/bin/python -m tactibench schema && pnpm gen:types
```

## What is here

| Path | What it does |
| --- | --- |
| `src/PitchGL.tsx` | The three.js view: pitch, players, passes and zones in the stadium |
| `src/stadium.ts` | Stands, roof and floodlights around the pitch |
| `src/pitchTexture.ts` | Pitch markings drawn to a canvas texture |
| `src/Pitch.tsx`, `src/pitchGeometry.tsx` | The flat 2D plan view (SVG) |
| `src/editor/` | Drag-to-edit sketch editor: tools, selection, undo/redo |
| `src/App.tsx`, `src/App.css` | Catalogue layout: entry list, scene, detail panels |
| `src/corpus.ts` | Loads `corpus/` into the UI |
| `src/generated/entry.ts` | Types generated from `schema/entry.schema.json` |
| `tactibench/` | Entry format (`models.py`), corpus checks (`corpus.py`), CLI |
| `corpus/` | The entries and sources |

Drag to orbit the 3D view, scroll to zoom.

## Not wired up yet

- **Saving.** The editor works in memory; Save reports that nothing was stored.
  Hook a backend into `src/editor/save.ts`.
- **Data.** The 4 entries in `corpus/` are carried over from TactiBench 1 as
  examples of the format.

## Screenshots

```bash
pnpm dev &
node scripts/shot.mjs --out shots/x.png --entry 3
```

Drives Playwright against the dev server and prints console errors and the
WebGL renderer it got. Run it on the real GPU: forcing a software renderer
hides fog, depth and shadow bugs.
