/**
 * Loads the sample entries bundled in `src/data`.
 *
 * Placeholder data carried over from TactiBench 1 so the stadium has something
 * to draw. Replace it, or swap `loadCorpus` for a real backend.
 */

import type {
  Arrow,
  MarkerTeam,
  Point,
  Definition,
  Evidence,
  GoldQuery,
  PlayerMarker,
  Review,
  Scene,
  TactiBenchEntry,
  Threshold,
  TimeWindow,
  Zone,
} from './generated/entry'

export type { Arrow, MarkerTeam, PlayerMarker, Point, Scene, TactiBenchEntry, Zone }

/** A sketch scene with its optional collections filled in by the loader. */
export type LoadedScene = Scene & { arrows: Arrow[]; zones: Zone[] }

/**
 * An entry with every optional collection filled in.
 *
 * Fields with defaults in the Pydantic models are not `required` in the JSON
 * Schema, so the generated types mark them optional — correctly, because a
 * hand-authored entry file really can omit `arrows` or `related`. Normalising
 * once here means the rest of the app reads a complete object instead of
 * guarding at every use.
 */
export interface LoadedEntry extends TactiBenchEntry {
  definition: Definition & {
    thresholds: Threshold[]
    time_window: (TimeWindow & { unit: NonNullable<TimeWindow['unit']> }) | null
  }
  sketch: LoadedScene
  query: GoldQuery & { open_questions: string[] }
  evidence: Evidence & { datasets: string[] }
  review: Review & { reviewers: string[] }
  conflicts_with: string[]
  related: string[]
}

function normalise(entry: TactiBenchEntry): LoadedEntry {
  return {
    ...entry,
    definition: {
      ...entry.definition,
      thresholds: entry.definition.thresholds ?? [],
      time_window: entry.definition.time_window
        ? {
            ...entry.definition.time_window,
            unit: entry.definition.time_window.unit ?? 'seconds',
          }
        : null,
    },
    sketch: {
      ...entry.sketch,
      arrows: entry.sketch.arrows ?? [],
      zones: entry.sketch.zones ?? [],
    },
    query: { ...entry.query, open_questions: entry.query.open_questions ?? [] },
    evidence: { ...entry.evidence, datasets: entry.evidence.datasets ?? [] },
    review: { ...entry.review, reviewers: entry.review.reviewers ?? [] },
    conflicts_with: entry.conflicts_with ?? [],
    related: entry.related ?? [],
  }
}

export interface Source {
  source_id: string
  kind: string
  title: string
  publisher: string
  url?: string | null
  accessed?: string | null
  rights: string
}

const entryModules = import.meta.glob<{ default: TactiBenchEntry }>(
  './data/entries/*.json',
)

const sourceModules = import.meta.glob<{ default: Source }>(
  './data/sources/*.json',
)

const byFamilyThenId = (a: LoadedEntry, b: LoadedEntry) =>
  a.family === b.family
    ? a.pattern_id.localeCompare(b.pattern_id)
    : a.family.localeCompare(b.family)

export interface Corpus {
  entries: LoadedEntry[]
  sources: Record<string, Source>
  /**
   * The hash of each entry's sketch as the schema sees it.
   *
   * Sent back with a save so a backend can refuse to overwrite a file that
   * changed underneath. Empty until saving is wired up.
   */
  sketchShas: Record<string, string>
}

export const EMPTY_CORPUS: Corpus = { entries: [], sources: {}, sketchShas: {} }

/** The bundled sample data. */
async function loadBundled(): Promise<Corpus> {
  const entries = await Promise.all(
    Object.values(entryModules).map(async (load) => normalise((await load()).default)),
  )
  const sources = await Promise.all(Object.values(sourceModules).map((load) => load()))
  return {
    entries: entries.sort(byFamilyThenId),
    sources: Object.fromEntries(sources.map((m) => [m.default.source_id, m.default])),
    sketchShas: {},
  }
}

/** Read the corpus. Saving is not wired up, so there are no shas to track. */
export async function loadCorpus(): Promise<Corpus> {
  return loadBundled()
}

/**
 * Connected components of the `related` / `conflicts_with` graph.
 *
 * Mirrors `group_entries` in the Python tooling: linked entries describe one
 * concept, so an evaluation split must keep them together. Shown in the
 * catalogue so an author can see what a new link commits them to.
 */
export function leakageGroups(all: LoadedEntry[]): Record<string, string> {
  const parent: Record<string, string> = {}
  for (const entry of all) parent[entry.pattern_id] = entry.pattern_id

  const find = (x: string): string => {
    while (parent[x] !== x) {
      parent[x] = parent[parent[x]]
      x = parent[x]
    }
    return x
  }

  for (const entry of all) {
    for (const target of [...entry.related, ...entry.conflicts_with]) {
      if (!(target in parent)) continue
      const a = find(entry.pattern_id)
      const b = find(target)
      if (a === b) continue
      const [lo, hi] = [a, b].sort()
      parent[hi] = lo
    }
  }

  const members: Record<string, string[]> = {}
  for (const id of Object.keys(parent)) (members[find(id)] ??= []).push(id)

  const groups: Record<string, string> = {}
  for (const group of Object.values(members)) {
    const label = group.slice().sort()[0]
    for (const id of group) groups[id] = label
  }
  return groups
}
