# TactiBench 2.0

The 3D stadium and catalogue UI from TactiBench, kept as the base for the new
project. Everything else (data model, corpus, tooling) is up for rework.

## Run it

```bash
pnpm install
pnpm dev        # http://localhost:5173
pnpm test
pnpm build
```

Needs Node 22.9 or newer and pnpm.

## What is here

| Path | What it does |
| --- | --- |
| `src/PitchGL.tsx` | The three.js view: pitch, players, passes and zones in the stadium |
| `src/stadium.ts` | Stands, roof and floodlights around the pitch |
| `src/pitchTexture.ts` | Pitch markings drawn to a canvas texture |
| `src/Pitch.tsx`, `src/pitchGeometry.tsx` | The flat 2D plan view (SVG) |
| `src/editor/` | Drag-to-edit sketch editor: tools, selection, undo/redo |
| `src/App.tsx`, `src/App.css` | Catalogue layout: entry list, scene, detail panels |
| `src/corpus.ts` | Loads and normalises the entries |
| `src/data/` | Placeholder sample entries carried over from TactiBench 1 |
| `src/generated/entry.ts` | Types generated from `src/data/entry.schema.json` (`pnpm gen:types`) |

Drag to orbit the 3D view, scroll to zoom.

## Not wired up yet

- **Saving.** The editor works in memory; Save reports that nothing was stored.
  Hook a backend into `src/editor/save.ts`.
- **Data.** `src/data/` is demo content. Replace it, or change `loadCorpus` in
  `src/corpus.ts` to fetch from a real source.

## Screenshots

```bash
pnpm dev &
node scripts/shot.mjs --out shots/x.png --entry 3
```

Drives Playwright against the dev server and prints console errors and the
WebGL renderer it got. Run it on the real GPU: forcing a software renderer
hides fog, depth and shadow bugs.
