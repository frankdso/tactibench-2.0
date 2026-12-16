/**
 * Loads the corpus from ../corpus. The Python validator reads the same files.
 */

import type {
  Arrow,
  Definition,
  Entry,
  Evidence,
  Marker,
  Point,
  Query,
  Review,
  Sketch,
  Threshold,
  TimeWindow,
  Zone,
} from './generated/entry'

export type TactiBenchEntry = Entry
export type Scene = Sketch
export type PlayerMarker = Marker
export type MarkerTeam = Marker['team']
export type { Arrow, Point, Zone }

export type LoadedScene = Sketch & { arrows: Arrow[]; zones: Zone[] }

// Fields with defaults come through as optional, so fill them in once here.
export interface LoadedEntry extends Entry {
  definition: Definition & { thresholds: Threshold[]; time_window: TimeWindow | null }
  sketch: LoadedScene
  query: Query & { open_questions: string[] }
  evidence: Evidence & { datasets: string[] }
  review: Review & { status: NonNullable<Review['status']>; reviewers: string[] }
  conflicts_with: string[]
  related: string[]
}

function normalise(entry: Entry): LoadedEntry {
  const review = entry.review ?? {}
  return {
    ...entry,
    definition: {
      ...entry.definition,
      thresholds: entry.definition.thresholds ?? [],
      time_window: entry.definition.time_window ?? null,
    },
    sketch: {
      ...entry.sketch,
      arrows: entry.sketch.arrows ?? [],
      zones: entry.sketch.zones ?? [],
    },
    query: { ...entry.query, open_questions: entry.query.open_questions ?? [] },
    evidence: { ...entry.evidence, datasets: entry.evidence.datasets ?? [] },
    review: { ...review, status: review.status ?? 'draft', reviewers: review.reviewers ?? [] },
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
  '../corpus/entries/*.json',
)

const sourceModules = import.meta.glob<{ default: Source }>(
  '../corpus/sources/*.json',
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

/** The corpus as it is on disk now, when `python -m tactibench serve` is running. */
async function loadLive(): Promise<Corpus | null> {
  try {
    const [e, s] = await Promise.all([fetch('/api/entries?full=1'), fetch('/api/sources')])
    if (!e.ok || !s.ok) return null
    const [entryData, sourceData] = [await e.json(), await s.json()]
    if (!Array.isArray(entryData.entries) || !Array.isArray(sourceData.sources)) return null
    const entries = (entryData.entries as TactiBenchEntry[]).map(normalise)
    const sources = sourceData.sources as Source[]
    return {
      entries: entries.sort(byFamilyThenId),
      sources: Object.fromEntries(sources.map((src) => [src.source_id, src])),
      sketchShas: {},
    }
  } catch {
    return null
  }
}

/** Read the corpus: live from the API if it's running (so saved audits show at once), else the bundled copy. */
export async function loadCorpus(): Promise<Corpus> {
  return (await loadLive()) ?? loadBundled()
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
