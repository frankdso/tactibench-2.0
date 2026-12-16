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

export const FAMILY_NAMES: Record<string, string> = {
  pressing: 'Pressing',
  transition: 'Transitions',
  passing_combination: 'Passing combinations',
  spatial_run: 'Spatial runs',
  other: 'Other',
}

const STATUS_NAMES: Record<string, string> = {
  draft: 'Draft',
  in_review: 'In review',
  reviewed: 'Reviewed',
  frozen: 'Frozen',
}

const REGISTERS: Record<string, string> = {
  coaching: 'Coach',
  broadcast: 'Commentator',
  analyst: 'Analyst',
  provider_spec: 'In the source’s words',
  academic: 'Academic',
}

const QUERY_STATUS: Record<string, string> = {
  executed: 'Runs',
  specification_reviewed: 'Written, not run yet',
  unresolved_syntax: 'Syntax still open',
}

const SPLITS: Record<string, string> = {
  dev: 'group stage',
  test: 'knockouts',
  euro2020: 'Euro 2020',
}

const TIERS: Record<string, string> = {
  A: 'Tier A · checked against StatsBomb',
  B: 'Tier B · no provider labels',
  C: 'Tier C · rival definitions',
}

// What each tier can and can't tell you, said plainly.
const TIER_NOTES: Record<string, string> = {
  A: 'Our rule rebuilds one of StatsBomb’s own labels and gets scored against it. That shows how closely we follow StatsBomb, not who’s right.',
  B: 'Nobody labels this one for us, so we count it and check a sample of clips by eye. That gives agreement, not how much the rule misses.',
  C: 'Other sources define the same idea differently. We keep each version and compare them; none of them is the right answer.',
}

const pct = (x: number) => `${Math.round(x * 100)}%`

// Notes and open questions mention other entries by id; show their titles instead.
function readable(text: string, titles: Record<string, string>) {
  return text.replace(/\b[a-z][a-z0-9]*(?:_[a-z0-9]+)+\b/g, (id) => titles[id] ?? id)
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
  return (
    <Section title="Definition">
      <p className="prose">{definition.text}</p>
      <ul className="roles" onMouseLeave={() => onHoverRole(null)} aria-label="Roles; hover to find them on the pitch">
        {definition.participants.map((participant) => (
          <li
            key={participant.name}
            className={`role role-${participant.team}`}
            onMouseEnter={() => onHoverRole(participant.name)}
            title={participant.description}
          >
            {participant.name.replace(/_/g, ' ')}
          </li>
        ))}
      </ul>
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
      status={audited ? `${audited} of ${entry.phrasings.length} checked` : 'Not checked yet'}
    >
      <div className="phrasings">
        {entry.phrasings.map((phrasing, i) => (
          <div className="phrasing" key={phrasing.text}>
            <span className="phrasing-register">
              {REGISTERS[phrasing.source_register] ?? phrasing.source_register}
              {phrasing.origin === 'cited' &&
                `, quoted from ${sources[phrasing.citation!.source_id]?.title ?? 'the source'}`}
            </span>
            <p className="phrasing-text">{phrasing.text}</p>
            {phrasing.audit && (
              <p className="phrasing-audit">
                {phrasing.audit.same_meaning ? 'Means the same' : 'Means something different'}, says{' '}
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
        <button onClick={() => setAuditing(!auditing)}>{auditing ? 'Done' : 'Check these'}</button>
      </div>
      {auditing && (
        <p className="note">
          Does each one say exactly what the definition says, with nothing added or left out? {status}
        </p>
      )}
    </Section>
  )
}

function Query({ entry, titles }: { entry: LoadedEntry; titles: Record<string, string> }) {
  const { query } = entry
  return (
    <Section title="Query" status={QUERY_STATUS[query.status]}>
      <pre className="query">{query.pitchql}</pre>
      {query.open_questions.length > 0 && (
        <>
          <h3 className="subhead">Still to decide</h3>
          <ul className="open-questions">
            {query.open_questions.map((question) => (
              <li key={question}>{readable(question, titles)}</li>
            ))}
          </ul>
        </>
      )}
    </Section>
  )
}

function Evidence({ entry, titles }: { entry: LoadedEntry; titles: Record<string, string> }) {
  const { evidence } = entry
  const named = evidence.datasets.filter((d) => d in DATASETS)
  const v = evidence.verification
  const raters = v?.raters ?? []
  const name = (id: string) => {
    const [base, ...rest] = id.split(' (')
    return (titles[base] ?? base.replace(/_/g, ' ')) + (rest.length ? ` (${rest.join(' (')}` : '')
  }
  return (
    <Section title="Evidence" status={TIERS[evidence.tier]}>
      <p className="prose">{TIER_NOTES[evidence.tier]}</p>
      <ul className="facts">
        {(evidence.results ?? []).map((r) => (
          <li className="fact" key={r.split}>
            <span className="fact-label">On the {SPLITS[r.split] ?? r.split}</span>
            <span className="fact-value">
              {pct(r.precision)} precision, {pct(r.recall)} recall
            </span>
          </li>
        ))}
        {evidence.hits && (
          <li className="fact">
            <span className="fact-label">Found in the {SPLITS[evidence.hits.split] ?? evidence.hits.split}</span>
            <span className="fact-value">
              {evidence.hits.count.toLocaleString()} in {evidence.hits.matches} games
            </span>
          </li>
        )}
        {v && (
          <li className="fact">
            <span className="fact-label">Clips to check</span>
            <span className="fact-value">
              {raters.length === 0
                ? `${v.hits_sampled + v.near_misses_sampled}, none labelled yet`
                : `labelled by ${raters.length}, precision ${v.precision ?? '–'}`}
            </span>
          </li>
        )}
        {(evidence.overlaps ?? []).map((o) => (
          <li className="fact" key={o.other + o.split}>
            <span className="fact-label">Both find, with {name(o.other)}</span>
            <span className="fact-value">
              {o.both.toLocaleString()} of these {o.count.toLocaleString()}
            </span>
          </li>
        ))}
        {named.map((dataset) => (
          <li className="fact" key={dataset}>
            <span className="fact-label">Data</span>
            <span className="fact-value">{DATASETS[dataset].title}</span>
          </li>
        ))}
      </ul>
      {evidence.notes && (
        <details className="more">
          <summary>Notes</summary>
          <p className="note">{readable(evidence.notes, titles)}</p>
        </details>
      )}
    </Section>
  )
}

function Links({
  entry,
  titles,
  onSelect,
}: {
  entry: LoadedEntry
  titles: Record<string, string>
  onSelect: (id: string) => void
}) {
  const rows: [string, string[]][] = [
    ['Rival definitions', entry.conflicts_with],
    ['Related', entry.related],
  ]
  if (rows.every(([, ids]) => ids.length === 0)) return null

  return (
    <Section title="See also">
      <div className="links">
        {rows
          .filter(([, ids]) => ids.length > 0)
          .map(([label, ids]) => (
            <div className="link-row" key={label}>
              <span className="link-label">{label}</span>
              <span className="link-list">
                {ids.map((id) => (
                  <button className="link-button" key={id} onClick={() => onSelect(id)}>
                    {titles[id] ?? id}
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
        `${entry.title} has been ${entry.review.status}. Saving a new sketch ` +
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
  const titles = useMemo(() => Object.fromEntries(entries.map((e) => [e.pattern_id, e.title])), [entries])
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
        <p className="note">Loading…</p>
      </main>
    )
  }

  const header = (
    <header className="stage-head">
      <div>
        <h1 className="entry-title display">{entry.title}</h1>
        <p className="entry-meta">
          {FAMILY_NAMES[entry.family] ?? entry.family} · {STATUS_NAMES[entry.review.status]}
        </p>
      </div>

      <div className="view-toggle">
        <button aria-pressed={view === 'perspective'} onClick={() => setView('perspective')}>
          3D
        </button>
        <button aria-pressed={view === 'plan'} onClick={() => setView('plan')}>
          Flat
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
          <div className="rail-pages">
            {(
              [
                ['catalogue', 'Tactics'],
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
                  if (target === 'catalogue') setView('perspective')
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
                {e.title}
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
        <HardSet titles={titles} />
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
          {view === 'perspective' && <p className="viewport-hint">Drag to turn, scroll to zoom</p>}
          <ExportSvg scene={entry.sketch} id={entry.pattern_id} title={entry.title} />
        </div>
      </section>

      <aside className="inspector">
        <Definition entry={entry} onHoverRole={setHoveredRole} />
        <Phrasings key={entry.pattern_id} entry={entry} sources={sources} onSaved={refresh} />
        <Query entry={entry} titles={titles} />
        <Evidence entry={entry} titles={titles} />
        <Links entry={entry} titles={titles} onSelect={setSelectedId} />
      </aside>
        </>
      )}
    </div>
  )
}
