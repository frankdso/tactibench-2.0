/**
 * Catalogue and entry inspector.
 *
 * The tool's job is to show whether an entry's definition, phrasings, sketch
 * and query all say the same thing, so the inspector puts them on one page in
 * that order and lets you hover a participant role to find it on the pitch.
 */

import { useEffect, useMemo, useState } from 'react'
import './App.css'
import Card from './Card'
import HardSet from './HardSet'
import Validation from './Validation'
import Coverage from './Coverage'
import ExportSvg from './ExportSvg'
import Pitch from './Pitch'
import PitchGL from './PitchGL'
import EditablePitch from './editor/EditablePitch'
import SelectionInspector from './editor/SelectionInspector'
import Toolbar from './editor/Toolbar'
import { useEditor } from './editor/useEditor'
import { post, savedName, saveName } from './api'
import type { Tool } from './editor/tools'
import type { Selection } from './editor/scene'
import datasetRegistry from './data/datasets.json'
import {
  EMPTY_CORPUS,
  leakageGroups,
  loadCorpus,
  type Corpus,
  type LoadedEntry,
  type Source,
} from './corpus'

interface DatasetInfo {
  title: string
  coverage: string
  access: string
  has_events: boolean
  has_tracking: boolean
  ships_video: boolean
  verification_mode: 'video' | 'animation'
  notes: string
}

const DATASETS = datasetRegistry as Record<string, DatasetInfo>

const FAMILY_NAMES: Record<string, string> = {
  pressing: 'Pressing',
  transition: 'Transitions',
  passing_combination: 'Passing combinations',
  spatial_run: 'Spatial runs',
}

const COMPARATORS: Record<string, string> = {
  lt: '<',
  lte: '≤',
  gt: '>',
  gte: '≥',
  eq: '=',
}

const UNITS: Record<string, string> = {
  seconds: 's',
  metres: 'm',
  m_per_s: 'm/s',
  sb_units: ' SB units',
  count: '',
  degrees: '°',
  fraction: '',
}

const QUERY_STATUS: Record<string, string> = {
  executed: 'Executed',
  specification_reviewed: 'Reviewed against the definition, never run',
  unresolved_syntax: 'Syntax still open',
}

/** What each tier's evidence cannot support. Stated wherever a tier is shown. */
const TIER_LIMITS: Record<string, string> = {
  A: 'Flags and primitives come from one provider, so agreement measures conformance to their spec, not independent recognition of the event.',
  B: 'Reviewers judge a sample of retrieved cases and near-misses. That supports agreement figures, not a recall estimate for the whole corpus.',
  C: 'Contested definitions. Competing interpretations are preserved rather than resolved, so there is no single correct answer to score against.',
}

function Section({
  title,
  status,
  children,
}: {
  title: string
  status?: string
  children: React.ReactNode
}) {
  return (
    <section className="section">
      <div className="section-head">
        <h2 className="section-title">{title}</h2>
        {status && <p className="section-status">{status}</p>}
      </div>
      {children}
    </section>
  )
}

function Definition({
  entry,
  onHoverRole,
}: {
  entry: LoadedEntry
  onHoverRole: (role: string | null) => void
}) {
  const { definition } = entry
  const window = definition.time_window
  return (
    <Section title="Definition" status={definition.coordinate_convention}>
      <p className="prose">{definition.text}</p>

      <ul className="facts">
        {window && (
          <>
            <li className="fact">
              <span className="fact-label">Window</span>
              <span className="fact-value">
                {window.duration}
                s · {window.clock.replace('_', ' ')}
              </span>
            </li>
          </>
        )}
        {definition.thresholds.map((threshold) => (
          <li className="fact" key={threshold.name}>
            <span className="fact-label">{threshold.name.replace(/_/g, ' ')}</span>
            <span className="fact-value">
              {COMPARATORS[threshold.comparator]} {threshold.value}
              {UNITS[threshold.unit]}
            </span>
          </li>
        ))}
      </ul>

      {window && (
        <p className="note">Measured from {window.anchor}.</p>
      )}

      <ul className="roles" onMouseLeave={() => onHoverRole(null)}>
        {definition.participants.map((participant) => (
          <li
            key={participant.name}
            className={`role role-${participant.team}`}
            onMouseEnter={() => onHoverRole(participant.name)}
            title={participant.description}
          >
            {participant.name.replace(/_/g, ' ')}{' '}
            <span className="role-count">{participant.cardinality}</span>
          </li>
        ))}
      </ul>
      <p className="note">Hover a role to find it on the pitch.</p>
    </Section>
  )
}

function Phrasings({
  entry,
  sources,
  onSaved,
}: {
  entry: LoadedEntry
  sources: Record<string, Source>
  onSaved: () => void
}) {
  const registers = new Set(entry.phrasings.map((p) => p.source_register))
  const audited = entry.phrasings.filter((p) => p.audit).length
  const [auditing, setAuditing] = useState(false)
  const [name, setName] = useState(savedName)
  const [notes, setNotes] = useState<Record<number, string>>({})
  const [status, setStatus] = useState('')

  async function audit(index: number, same: boolean) {
    if (!name.trim()) {
      setStatus('Add your name first.')
      return
    }
    saveName(name)
    const reply = await post(`/api/entries/${entry.pattern_id}/audits`, {
      checked_by: name,
      audits: [{ index, text: entry.phrasings[index].text, same_meaning: same, notes: notes[index] ?? '' }],
    })
    setStatus(reply.ok ? `Saved: phrasing ${index + 1} ${same ? 'means the same' : 'means something different'}.` : reply.message)
    if (reply.ok) onSaved()
  }

  return (
    <Section
      title="Phrasings"
      status={`${entry.phrasings.length} across ${registers.size} registers · ${audited} audited`}
    >
      <div className="phrasings">
        {entry.phrasings.map((phrasing, i) => (
          <div className="phrasing" key={phrasing.text}>
            <span className="phrasing-register">
              {phrasing.source_register.replace(/_/g, ' ')}
              {phrasing.origin === 'cited' &&
                ` · ${sources[phrasing.citation!.source_id]?.title ?? phrasing.citation!.source_id}`}
              {phrasing.origin === 'written' && ' · written by us'}
            </span>
            <p className="phrasing-text">{phrasing.text}</p>
            {phrasing.audit && (
              <p className="phrasing-audit">
                {phrasing.audit.same_meaning ? 'Same meaning' : 'Different meaning'}, checked by{' '}
                {phrasing.audit.checked_by}
                {phrasing.audit.notes ? `: ${phrasing.audit.notes}` : ''}
              </p>
            )}
            {auditing && (
              <div className="phrasing-check">
                <input
                  value={notes[i] ?? ''}
                  onChange={(e) => setNotes({ ...notes, [i]: e.target.value })}
                  placeholder="Note (optional)"
                  aria-label={`Note on phrasing ${i + 1}`}
                />
                <button onClick={() => audit(i, true)}>Same meaning</button>
                <button onClick={() => audit(i, false)}>Different</button>
              </div>
            )}
          </div>
        ))}
      </div>
      <div className="audit-bar">
        {auditing && (
          <input
            value={name}
            onChange={(e) => setName(e.target.value)}
            placeholder="Your name"
            aria-label="Your name"
          />
        )}
        <button onClick={() => setAuditing(!auditing)}>{auditing ? 'Done auditing' : 'Audit phrasings'}</button>
      </div>
      {auditing && (
        <p className="note">
          Does each phrasing say exactly what the definition says: same roles, same thresholds, nothing added? {status}
        </p>
      )}
    </Section>
  )
}

function Query({ entry }: { entry: LoadedEntry }) {
  const { query } = entry
  return (
    <Section
      title="Gold query"
      status={`${QUERY_STATUS[query.status]} · PitchQL ${query.pitchql_version}`}
    >
      <pre className="query">{query.pitchql}</pre>
      {query.evaluator && (
        <p className="note">Run by {query.evaluator}, which is a reference evaluator, not a PitchQL compiler.</p>
      )}
      {query.open_questions.length > 0 && (
        <ul className="open-questions">
          {query.open_questions.map((question) => (
            <li key={question}>{question}</li>
          ))}
        </ul>
      )}
    </Section>
  )
}

function Evidence({ entry }: { entry: LoadedEntry }) {
  const { evidence } = entry
  const named = evidence.datasets.filter((d) => d in DATASETS)
  const mode = named.some((d) => DATASETS[d].ships_video) ? 'video' : '2-D animation'
  return (
    <Section
      title="Evidence"
      status={`Tier ${evidence.tier} · ${evidence.availability.replace(/_/g, ' ')}`}
    >
      <p className="prose">{TIER_LIMITS[evidence.tier]}</p>
      <ul className="facts">
        {evidence.verification && (
          <li className="fact">
            <span className="fact-label">Review clips </span>
            <span className="fact-value">{mode} on /verify.html</span>
          </li>
        )}
        {evidence.verification && (
          <li className="fact">
            <span className="fact-label">Human review </span>
            <span className="fact-value">
              {(evidence.verification.raters ?? []).length === 0
                ? `not done yet · ${evidence.verification.hits_sampled} hits and ${evidence.verification.near_misses_sampled} near-misses waiting (of ${evidence.verification.hits_found} found)`
                : `${(evidence.verification.raters ?? []).length} raters · precision ${evidence.verification.precision ?? '–'} · kappa ${evidence.verification.kappa ?? '–'}`}
            </span>
          </li>
        )}
        {evidence.provider_flag && (
          <li className="fact">
            <span className="fact-label">Reproduces flag </span>
            <span className="fact-value">{evidence.provider_flag}</span>
          </li>
        )}
      </ul>
      {named.length > 0 && (
        <ul className="facts">
          {named.map((dataset) => (
            <li className="fact" key={dataset}>
              <span className="fact-label">{DATASETS[dataset].title}</span>
              <span className="fact-value">{DATASETS[dataset].coverage}</span>
            </li>
          ))}
        </ul>
      )}
      {((evidence.results ?? []).length > 0 || (evidence.overlaps ?? []).length > 0 || evidence.hits) && (
        <ul className="facts">
          {evidence.hits && (
            <li className="fact">
              <span className="fact-label">Hits on {evidence.hits.split}</span>
              <span className="fact-value">
                {evidence.hits.count} in {evidence.hits.matches} matches ({evidence.hits.unit})
              </span>
            </li>
          )}
          {(evidence.results ?? []).map((r) => (
            <li className="fact" key={r.split}>
              <span className="fact-label">F1 on {r.split}</span>
              <span className="fact-value">
                {r.f1} (P {r.precision}, R {r.recall})
              </span>
            </li>
          ))}
          {(evidence.overlaps ?? []).map((o) => (
            <li className="fact" key={o.other + o.split}>
              <span className="fact-label">Agrees with {o.other}</span>
              <span className="fact-value">
                {o.both} of {o.count} · Jaccard {o.jaccard ?? '–'}
              </span>
            </li>
          ))}
        </ul>
      )}
      {evidence.notes && <p className="note">{evidence.notes}</p>}
    </Section>
  )
}

function Links({
  entry,
  group,
  onSelect,
}: {
  entry: LoadedEntry
  group: string[]
  onSelect: (id: string) => void
}) {
  const rows: [string, string[]][] = [
    ['Conflicts with', entry.conflicts_with],
    ['Related', entry.related],
  ]
  if (group.length < 2 && rows.every(([, ids]) => ids.length === 0)) return null

  return (
    <Section
      title="Links"
      status={
        group.length > 1
          ? `${group.length} entries must stay on the same side of any split`
          : undefined
      }
    >
      <div className="links">
        {rows
          .filter(([, ids]) => ids.length > 0)
          .map(([label, ids]) => (
            <div className="link-row" key={label}>
              <span className="link-label">{label}</span>
              <span>
                {ids.map((id) => (
                  <button
                    className="link-button"
                    key={id}
                    onClick={() => onSelect(id)}
                  >
                    {id}
                  </button>
                ))}
              </span>
            </div>
          ))}
      </div>
    </Section>
  )
}

function Editor({
  entry,
  loadedSha,
  header,
  onDirtyChange,
  onSaved,
}: {
  entry: LoadedEntry
  /** The sha of the sketch as loaded, so a save can prove what it overwrites. */
  loadedSha: string | null
  /** The stage header, so the editor occupies the same two grid cells. */
  header: React.ReactNode
  /** Lifted so App can guard entry and view switches while work is unsaved. */
  onDirtyChange: (dirty: boolean) => void
  onSaved: () => void
}) {
  const editor = useEditor(entry, loadedSha)
  const [tool, setTool] = useState<Tool>('select')
  const [selection, setSelection] = useState<Selection | null>(null)

  useEffect(() => {
    onDirtyChange(editor.isDirty)
  }, [editor.isDirty, onDirtyChange])

  // Leaving with unsaved work loses it: the scene lives in memory until saved.
  useEffect(() => {
    if (!editor.isDirty) return
    const warn = (event: BeforeUnloadEvent) => event.preventDefault()
    window.addEventListener('beforeunload', warn)
    return () => window.removeEventListener('beforeunload', warn)
  }, [editor.isDirty])

  const reviewed = entry.review.status === 'reviewed' || entry.review.status === 'frozen'

  const onSave = async () => {
    if (
      reviewed &&
      !window.confirm(
        `${entry.pattern_id} has been ${entry.review.status}. Saving a new sketch ` +
          `sends it back to draft so it is reviewed again. Continue?`,
      )
    ) {
      return
    }
    const outcome = await editor.save()
    if (outcome.ok) onSaved()
  }

  const findings = editor.result
    ? [...editor.result.entryFindings, ...editor.result.corpusFindings]
    : []

  return (
    <>
      <section className="stage">
        {header}
        <Toolbar
          tool={tool}
          onTool={setTool}
          canUndo={editor.canUndo}
          canRedo={editor.canRedo}
          onUndo={editor.undo}
          onRedo={editor.redo}
        />

        <div className="viewport">
          <EditablePitch
            scene={editor.scene}
            tool={tool}
            selection={selection}
            onSelect={setSelection}
            onSceneChange={editor.apply}
          />
          <ExportSvg scene={editor.scene} id={entry.pattern_id} title={entry.title} />
        </div>
      </section>

      <aside className="inspector">
        <div className="save-bar">
          <button
            type="button"
            onClick={onSave}
            disabled={editor.state === 'saving' || !editor.isDirty}
          >
            {editor.state === 'saving' ? 'Saving…' : 'Save sketch'}
          </button>
          <span className={`save-state ${editor.state}`}>
            {editor.state === 'failed'
              ? editor.result?.stale
                ? 'Not saved — the file changed on disk. Reload first.'
                : 'Not saved — see below.'
              : editor.isDirty
                ? 'Unsaved changes'
                : 'Saved'}
          </span>
        </div>

        {editor.result?.demoted && (
          <p className="note">Saved, and sent back to draft for review.</p>
        )}

        {findings.length > 0 && (
          <ul className="findings">
            {findings.map((f) => (
              <li key={`${f.where}:${f.message}`} className={f.severity}>
                <strong>{f.where}</strong> {f.message}
              </li>
            ))}
          </ul>
        )}

        <Section title="Selected">
          <SelectionInspector
            entry={entry}
            scene={editor.scene}
            selection={selection}
            onChange={editor.patch}
            onCaption={(caption) => editor.apply({ ...editor.scene, caption }, true)}
          />
        </Section>
      </aside>
    </>
  )
}

export default function App() {
  const [corpus, setCorpus] = useState<Corpus>(EMPTY_CORPUS)
  const [selectedId, setSelectedId] = useState('')
  const [hoveredRole, setHoveredRole] = useState<string | null>(null)
  const [editorDirty, setEditorDirty] = useState(false)
  const [view, setView] = useState<'perspective' | 'plan' | 'edit'>('perspective')
  const [page, setPage] = useState<'catalogue' | 'coverage' | 'card' | 'validation' | 'hardset'>('catalogue')

  /**
   * Ask before throwing away unsaved work.
   *
   * The scene lives in memory until it is saved, so leaving Edit or switching
   * entry discards it. Silently is the one thing that must not happen.
   */
  const mayDiscard = () =>
    !editorDirty ||
    window.confirm('This sketch has unsaved changes. Leave without saving?')

  const refresh = () => {
    void loadCorpus().then((next) => {
      setCorpus(next)
      setSelectedId((current) =>
        next.entries.some((e) => e.pattern_id === current)
          ? current
          : (next.entries[0]?.pattern_id ?? ''),
      )
    })
  }

  useEffect(() => {
    refresh()
    // Picks up edits made to the text half in a text editor, without a reload.
    window.addEventListener('focus', refresh)
    return () => window.removeEventListener('focus', refresh)
  }, [])

  const { entries, sources } = corpus
  const groups = useMemo(() => leakageGroups(entries), [entries])
  const entry = entries.find((e) => e.pattern_id === selectedId)

  const byFamily = useMemo(() => {
    const out: Record<string, LoadedEntry[]> = {}
    for (const e of entries) (out[e.family] ??= []).push(e)
    return out
  }, [entries])

  if (!entry) {
    return (
      <main className="inspector">
        <h1 className="entry-title display">No entries yet</h1>
        <p className="note">
          Create one with <code>tactibench new my_pattern</code>, then reload.
        </p>
      </main>
    )
  }

  const groupMembers = Object.entries(groups)
    .filter(([, g]) => g === groups[entry.pattern_id])
    .map(([id]) => id)

  const header = (
    <header className="stage-head">
      <div>
        <h1 className="entry-title display">{entry.title}</h1>
        <p className="entry-meta">
          <span>{entry.pattern_id}</span>
          <span>{FAMILY_NAMES[entry.family] ?? entry.family}</span>
          <span>{entry.review.status.replace(/_/g, ' ')}</span>
        </p>
      </div>

      {/* Plan is the authoritative view: it is the geometry the release
          ships. Perspective is for reading a sketch quickly. */}
      <div className="view-toggle">
        <button
          aria-pressed={view === 'perspective'}
          onClick={() => setView('perspective')}
        >
          Perspective
        </button>
        <button
          aria-pressed={view === 'plan'}
          onClick={() => setView('plan')}
        >
          Plan
        </button>
        <button aria-pressed={view === 'edit'} onClick={() => setView('edit')}>
          Edit
        </button>
      </div>
    </header>
  )

  return (
    <div className="app">
      <nav className="rail">
        <div className="rail-head">
          <h1 className="wordmark display">TactiBench</h1>
          <p className="rail-count">
            {entries.length} {entries.length === 1 ? 'entry' : 'entries'} ·{' '}
            {Object.keys(sources).length} sources
          </p>
          <div className="rail-pages">
            {(
              [
                ['coverage', 'Coverage'],
                ['validation', 'Validation'],
                ['hardset', 'Hard set'],
                ['card', 'Benchmark card'],
              ] as const
            ).map(([target, label]) => (
              <button
                key={target}
                className="rail-page"
                aria-current={page === target}
                onClick={() => {
                  if (page === target || (page === 'catalogue' && !mayDiscard())) return
                  setEditorDirty(false)
                  setPage(target)
                }}
              >
                {label}
              </button>
            ))}
          </div>
        </div>
        {Object.entries(byFamily).map(([family, familyEntries]) => (
          <div className="family" key={family}>
            <h2 className="family-name">{FAMILY_NAMES[family] ?? family}</h2>
            {familyEntries.map((e) => (
              <button
                className="entry-button"
                key={e.pattern_id}
                aria-current={page === 'catalogue' && e.pattern_id === selectedId}
                onClick={() => {
                  if (page !== 'catalogue') {
                    setPage('catalogue')
                    setSelectedId(e.pattern_id)
                    return
                  }
                  if (e.pattern_id === selectedId || !mayDiscard()) return
                  setEditorDirty(false)
                  setSelectedId(e.pattern_id)
                }}
              >
                <span>{e.title}</span>
                <span className="entry-tier">{e.evidence.tier}</span>
              </button>
            ))}
          </div>
        ))}
      </nav>

      {page === 'card' ? (
        <Card />
      ) : page === 'validation' ? (
        <Validation />
      ) : page === 'hardset' ? (
        <HardSet />
      ) : page === 'coverage' ? (
        <Coverage
          onOpen={(id) => {
            setSelectedId(id)
            setPage('catalogue')
          }}
        />
      ) : view === 'edit' ? (
        <Editor
          key={entry.pattern_id}
          entry={entry}
          loadedSha={corpus.sketchShas[entry.pattern_id] ?? null}
          header={header}
          onDirtyChange={setEditorDirty}
          onSaved={refresh}
        />
      ) : (
        <>
      <section className="stage">
        {header}

        <div className="viewport">
          {view === 'perspective' ? (
            <PitchGL key={entry.pattern_id} scene={entry.sketch} />
          ) : (
            <Pitch scene={entry.sketch} highlightParticipant={hoveredRole} />
          )}
          <p className="viewport-hint">
            {view === 'perspective'
              ? 'Drag to look around, scroll to zoom. Passes arc through the air; runs stay on the turf.'
              : 'Plan view — the geometry published with the release.'}
          </p>
          <ExportSvg scene={entry.sketch} id={entry.pattern_id} title={entry.title} />
        </div>
      </section>

      <aside className="inspector">
        <Definition entry={entry} onHoverRole={setHoveredRole} />
        <Phrasings key={entry.pattern_id} entry={entry} sources={sources} onSaved={refresh} />
        <Query entry={entry} />
        <Evidence entry={entry} />
        <Links entry={entry} group={groupMembers} onSelect={setSelectedId} />
      </aside>
        </>
      )}
    </div>
  )
}
