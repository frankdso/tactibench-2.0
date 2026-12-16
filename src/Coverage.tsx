// The coverage matrix page: how far each entry gets, from its definition to human review.
// Read left to right, the column totals show where coverage runs out.

import { useMemo, useState, type ReactNode } from 'react'
import {
  csv,
  data,
  filter,
  funnel,
  matrix,
  origin,
  review,
  scored,
  sorted,
  type CoverageRow,
  type Filters,
} from './coverageData'

const EVALUATOR: Record<string, string> = {
  detectors: 'Flag rule',
  event_rules: 'Event rule',
  tracking_detectors: 'Tracking rule',
  contested: 'Rival reading',
}

const FAMILY_NAMES: Record<string, string> = {
  pressing: 'Pressing',
  transition: 'Transitions',
  passing_combination: 'Passing combinations',
  spatial_run: 'Spatial runs',
  other: 'Other',
}

const ALL: Filters = { tier: 'all', family: 'all', runs: 'all', text: '' }

// Filled: done. Ring: started but waiting on something. Nothing: doesn't apply.
function Mark({ state }: { state: 'done' | 'waiting' }) {
  return <span className={`mark mark-${state}`} aria-hidden="true" />
}

function Cell({ state, children, title }: { state?: 'done' | 'waiting'; children?: ReactNode; title?: string }) {
  if (!state) return <td className="cov-empty" aria-label="no">–</td>
  return (
    <td title={title}>
      <span className="cov-cell">
        <Mark state={state} />
        <span>{children}</span>
      </span>
    </td>
  )
}

function Row({ row, onOpen }: { row: CoverageRow; onOpen: (id: string) => void }) {
  const runs = row.query_status === 'executed'
  const scores = scored(row)
  const audited = row.phrasings_audited
  return (
    <tr>
      <th scope="row">
        <button className="cov-entry" onClick={() => onOpen(row.pattern_id)}>
          {row.title}
        </button>
        <span className="cov-id">{row.pattern_id}</span>
        {row.gap && <span className="cov-gap">{row.gap}</span>}
      </th>
      <td className="cov-tier">{row.tier}</td>
      <td>{origin(row)}</td>
      <td>{data(row)}</td>
      <Cell state={runs ? 'done' : 'waiting'}>{runs ? EVALUATOR[row.evaluator ?? ''] ?? 'Yes' : 'Spec only'}</Cell>
      <Cell state={scores.length ? 'done' : undefined} title={row.provider_flag ? `against ${row.provider_flag}` : undefined}>
        {scores.map((s) => (
          <span key={s} className="cov-line">
            {s}
          </span>
        ))}
      </Cell>
      <Cell state={row.hits != null ? 'done' : undefined}>{row.hits?.toLocaleString()} hits</Cell>
      <Cell state={row.overlaps_with.length ? 'done' : undefined} title={row.overlaps_with.join(', ')}>
        {row.overlaps_with.length === 1 ? '1 rival' : `${row.overlaps_with.length} rivals`}
      </Cell>
      <Cell state={row.review_clips == null ? undefined : row.raters ? 'done' : 'waiting'}>{review(row)}</Cell>
      <Cell state={audited === row.phrasings ? 'done' : 'waiting'}>
        {audited} of {row.phrasings}
      </Cell>
    </tr>
  )
}

function Head({ value, of, label }: { value: number; of?: number; label: string }) {
  return (
    <th scope="col">
      <span className="cov-count display">
        {value}
        {of != null && <span className="cov-of"> / {of}</span>}
      </span>
      <span className="cov-label">{label}</span>
    </th>
  )
}

function download() {
  const link = document.createElement('a')
  link.href = URL.createObjectURL(new Blob([csv], { type: 'text/csv' }))
  link.download = 'tactibench-coverage.csv'
  link.click()
  setTimeout(() => URL.revokeObjectURL(link.href), 1000)
}

export default function Coverage({ onOpen }: { onOpen: (id: string) => void }) {
  const [filters, setFilters] = useState<Filters>(ALL)
  const rows = useMemo(() => sorted(matrix?.rows ?? []), [])
  const shown = useMemo(() => filter(rows, filters), [rows, filters])
  const f = useMemo(() => funnel(shown), [shown])
  const all = useMemo(() => funnel(rows), [rows])
  const families = useMemo(() => [...new Set(rows.map((r) => r.family))].sort(), [rows])
  const set = (change: Partial<Filters>) => setFilters((current) => ({ ...current, ...change }))

  if (!matrix) {
    return (
      <main className="coverage">
        <h1 className="entry-title display">No coverage matrix yet</h1>
        <p className="note">
          Run <code>python -m tactibench coverage</code>, then reload.
        </p>
      </main>
    )
  }

  return (
    <main className="coverage">
      <header className="cov-head">
        <div>
          <h1 className="entry-title display">Coverage</h1>
          <p className="cov-intro">
            How far each entry gets, from where its definition comes from to human review. {all.tactics} tactics are
            written as {all.entries} entries, and only {all.scored} of them can be scored against a provider's own labels.
          </p>
        </div>
        <button className="cov-download" onClick={download}>
          Download CSV
        </button>
      </header>

      <div className="cov-filters">
        <div className="view-toggle" role="group" aria-label="Tier">
          {(['all', 'A', 'B', 'C'] as const).map((t) => (
            <button key={t} aria-pressed={filters.tier === t} onClick={() => set({ tier: t })}>
              {t === 'all' ? 'All tiers' : `Tier ${t}`}
            </button>
          ))}
        </div>
        <div className="view-toggle" role="group" aria-label="Runs">
          {(
            [
              ['all', 'Run or not'],
              ['yes', 'Runs'],
              ['no', 'Spec only'],
            ] as const
          ).map(([value, label]) => (
            <button key={value} aria-pressed={filters.runs === value} onClick={() => set({ runs: value })}>
              {label}
            </button>
          ))}
        </div>
        <select value={filters.family} onChange={(e) => set({ family: e.target.value })} aria-label="Family">
          <option value="all">All families</option>
          {families.map((family) => (
            <option key={family} value={family}>
              {FAMILY_NAMES[family] ?? family}
            </option>
          ))}
        </select>
        <input
          type="search"
          value={filters.text}
          onChange={(e) => set({ text: e.target.value })}
          placeholder="Find an entry"
          aria-label="Find an entry"
        />
      </div>

      <div className="cov-scroll">
        <table className="cov-table">
          <thead>
            <tr>
              <Head value={f.entries} label="Entries" />
              <th scope="col" className="cov-tier">
                <span className="cov-label">Tier</span>
              </th>
              <Head value={f.provider} of={f.entries} label="Definition cites a provider" />
              <th scope="col">
                <span className="cov-label">Reads</span>
              </th>
              <Head value={f.runs} of={f.entries} label="Runs" />
              <Head value={f.scored} label="Scored against a provider flag" />
              <Head value={f.counted} label="Hits counted" />
              <Head value={f.compared} label="Compared with rival readings" />
              <Head value={f.clipsLabelled} of={f.clips} label="Review clips labelled" />
              <Head value={f.audited} of={f.phrasings} label="Phrasings audited" />
            </tr>
          </thead>
          <tbody>
            {shown.map((row) => (
              <Row key={row.pattern_id} row={row} onOpen={onOpen} />
            ))}
          </tbody>
        </table>
        {shown.length === 0 && (
          <p className="cov-none">
            No entries match these filters. <button onClick={() => setFilters(ALL)}>Clear filters</button>
          </p>
        )}
      </div>

      <p className="cov-key">
        <span className="cov-cell">
          <Mark state="done" /> done
        </span>
        <span className="cov-cell">
          <Mark state="waiting" /> started, waiting on people or a decision
        </span>
        <span>– doesn't apply to this entry</span>
      </p>
    </main>
  )
}
