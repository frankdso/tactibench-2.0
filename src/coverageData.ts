// The coverage matrix, as written by `python -m tactibench coverage` to results/coverage.json.

import csvText from '../results/coverage.csv?raw'

export interface CoverageRow {
  pattern_id: string
  title: string
  family: string
  conflict_group: string | null
  tier: 'A' | 'B' | 'C'
  availability: string
  source_kinds: string[]
  sources: string[]
  provider_definition: boolean
  own_thresholds: boolean
  primitives: string[]
  needs_360: boolean
  datasets: string[]
  provider_flag: string | null
  query_status: string
  evaluator: string | null
  evaluated_on: string[]
  evidence: string[]
  held_out: Record<string, { precision: number; recall: number }> | null
  hits: number | null
  review_clips: number | null
  raters: number | null
  overlaps_with: string[]
  phrasings: number
  phrasings_cited: number
  phrasings_audited: number
  review_status: string
  gap: string | null
}

export interface CoverageMatrix {
  splits: Record<string, string>
  columns: Record<string, string>
  totals: Record<string, unknown>
  rows: CoverageRow[]
}

const files = import.meta.glob<CoverageMatrix>('../results/coverage.json', {
  eager: true,
  import: 'default',
})

export const matrix: CoverageMatrix | undefined = Object.values(files)[0]
export const csv = csvText

const KIND_NAMES: Record<string, string> = {
  provider_spec: 'Provider',
  academic: 'Academic',
  coaching: 'Coaching',
  analysis: 'Analysis',
}

/** Where the definition comes from, in a few words. */
export function origin(row: CoverageRow) {
  const named = row.source_kinds.filter((k) => k !== 'internal').map((k) => KIND_NAMES[k] ?? k)
  const ours = row.own_thresholds || row.source_kinds.includes('internal')
  if (!named.length) return 'Ours'
  return ours ? `${named.join(', ')} + ours` : named.join(', ')
}

/** What the rule reads. */
export function data(row: CoverageRow) {
  if (row.availability === 'none' && !row.primitives.length) return 'Nothing usable'
  const parts: string[] = row.primitives.map((p) => (p === 'event' ? 'Events' : 'Tracking'))
  if (row.needs_360) parts.push('360 frames')
  const where = row.datasets.includes('idsse') ? 'IDSSE' : row.datasets.includes('statsbomb_open') ? 'StatsBomb' : ''
  return [parts.join(' + ') || 'Events', where].filter(Boolean).join(', ')
}

const pct = (x: number) => `${Math.round(x * 100)}%`

/** Tier A held-out scores, one line per split. */
export function scored(row: CoverageRow) {
  if (!row.held_out) return []
  return Object.entries(row.held_out).map(
    ([split, s]) => `${split === 'euro2020' ? 'Euro' : 'Test'} P ${pct(s.precision)}, R ${pct(s.recall)}`,
  )
}

export function review(row: CoverageRow) {
  if (row.review_clips == null) return null
  return row.raters ? `${row.review_clips} clips, ${row.raters} raters` : `${row.review_clips} clips, unlabelled`
}

export interface Funnel {
  entries: number
  tactics: number
  provider: number
  runs: number
  scored: number
  counted: number
  compared: number
  clips: number
  clipsLabelled: number
  phrasings: number
  audited: number
}

export function funnel(rows: CoverageRow[]): Funnel {
  const groups = new Set(rows.map((r) => r.conflict_group ?? r.pattern_id))
  return {
    entries: rows.length,
    tactics: groups.size,
    provider: rows.filter((r) => r.provider_definition).length,
    runs: rows.filter((r) => r.query_status === 'executed').length,
    scored: rows.filter((r) => r.held_out).length,
    counted: rows.filter((r) => r.hits != null).length,
    compared: rows.filter((r) => r.overlaps_with.length).length,
    clips: rows.reduce((n, r) => n + (r.review_clips ?? 0), 0),
    clipsLabelled: rows.reduce((n, r) => n + (r.raters ? (r.review_clips ?? 0) : 0), 0),
    phrasings: rows.reduce((n, r) => n + r.phrasings, 0),
    audited: rows.reduce((n, r) => n + r.phrasings_audited, 0),
  }
}

export interface Filters {
  tier: 'all' | 'A' | 'B' | 'C'
  family: string
  runs: 'all' | 'yes' | 'no'
  text: string
}

export function filter(rows: CoverageRow[], f: Filters) {
  const text = f.text.trim().toLowerCase()
  return rows.filter(
    (r) =>
      (f.tier === 'all' || r.tier === f.tier) &&
      (f.family === 'all' || r.family === f.family) &&
      (f.runs === 'all' || (r.query_status === 'executed') === (f.runs === 'yes')) &&
      (!text || r.title.toLowerCase().includes(text) || r.pattern_id.includes(text)),
  )
}

const TIER_ORDER = { A: 0, B: 1, C: 2 }

export function sorted(rows: CoverageRow[]) {
  return rows
    .slice()
    .sort(
      (a, b) =>
        TIER_ORDER[a.tier] - TIER_ORDER[b.tier] ||
        a.family.localeCompare(b.family) ||
        a.title.localeCompare(b.title),
    )
}
