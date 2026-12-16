// Tier C hard set: moments where rival readings of one idea disagree. A reviewer says whether each one is
// an instance of the idea; what each reading says stays hidden until they have answered.

import { useEffect, useMemo, useState } from 'react'
import Pitch from './Pitch'
import { get, post, savedName, saveName } from './api'
import type { LoadedScene } from './corpus'

interface Case {
  case: string
  group: string
  question: string
  match_id: number
  event_id: string
  period: number
  clock: string
  readings: Record<string, boolean>
}

interface HardSetFile {
  set: string
  seed: number
  cases: Case[]
}

interface Scene {
  match: string
  what: string
  detail: string
  players_shown: number
  scene: LoadedScene
}

type Answer = 'yes' | 'no' | 'depends'
type Ruling = { answer: Answer; note: string }

const files = import.meta.glob<HardSetFile>('../results/tier_c/hard_set.json', { eager: true, import: 'default' })
const hard: HardSetFile | undefined = Object.values(files)[0]

const ANSWERS: { value: Answer; label: string; key: string }[] = [
  { value: 'yes', label: 'Yes', key: 'y' },
  { value: 'no', label: 'No', key: 'n' },
  { value: 'depends', label: 'Depends on the definition', key: 'd' },
]

const storeKey = (set: string, name: string) => `tactibench.rulings.${set}.${name.trim().toLowerCase()}`

function load(set: string, name: string): Record<string, Ruling> {
  if (!name.trim()) return {}
  try {
    return JSON.parse(localStorage.getItem(storeKey(set, name)) ?? '{}')
  } catch {
    return {}
  }
}

export default function HardSet() {
  const [name, setName] = useState(savedName)
  const [index, setIndex] = useState(0)
  const [rulings, setRulings] = useState<Record<string, Ruling>>(() => (hard ? load(hard.set, savedName()) : {}))
  const [scene, setScene] = useState<Scene | null>(null)
  const [sceneError, setSceneError] = useState('')
  const [status, setStatus] = useState('')

  const cases = hard?.cases ?? []
  const current = cases[index]
  const ruling = current ? rulings[current.case] : undefined

  useEffect(() => {
    if (!current) return
    let live = true
    setScene(null)
    setSceneError('')
    void get<Scene>(`/api/hardset/cases/${current.case}/scene`).then((reply) => {
      if (!live) return
      if (reply.ok) setScene(reply.data)
      else setSceneError(reply.message)
    })
    return () => {
      live = false
    }
  }, [current])

  const byGroup = useMemo(() => {
    const out: Record<string, number[]> = {}
    cases.forEach((c, i) => (out[c.group] ??= []).push(i))
    return out
  }, [cases])

  if (!hard || !current) {
    return (
      <main className="hard">
        <h1 className="entry-title display">No hard set yet</h1>
        <p className="note">
          Run <code>python -m tactibench hardset</code>, then reload.
        </p>
      </main>
    )
  }

  function rename(next: string) {
    setName(next)
    saveName(next)
    setRulings(load(hard!.set, next))
  }

  function rule(change: Partial<Ruling>) {
    if (!name.trim()) {
      setStatus('Add your name first, so your rulings are kept apart from anyone else’s.')
      return
    }
    const next = { ...rulings, [current.case]: { answer: ruling?.answer ?? 'yes', note: ruling?.note ?? '', ...change } }
    setRulings(next)
    localStorage.setItem(storeKey(hard!.set, name), JSON.stringify(next))
    setStatus('')
  }

  async function send() {
    const reply = await post<{ ruled: number }>('/api/hardset/rulings', { set: hard!.set, reviewer: name, rulings })
    setStatus(reply.ok ? `Saved ${reply.data.ruled} rulings to results/tier_c/rulings/.` : reply.message)
  }

  const done = cases.filter((c) => rulings[c.case]).length

  return (
    <main className="hard">
      <aside className="hard-list">
        <label className="verify-rater">
          Your name
          <input value={name} onChange={(e) => rename(e.target.value)} placeholder="e.g. Khush" />
        </label>
        <p className="verify-progress">
          {done} of {cases.length} ruled on
        </p>
        {Object.entries(byGroup).map(([group, ids]) => (
          <div key={group} className="hard-group">
            <h2 className="family-name">{group.replace(/_/g, ' ')}</h2>
            {ids.map((i) => (
              <button
                key={cases[i].case}
                className="entry-button"
                aria-current={i === index}
                onClick={() => setIndex(i)}
              >
                <span>{cases[i].case.replace(/_/g, ' ')}</span>
                <span className="entry-tier">{rulings[cases[i].case]?.answer ?? '·'}</span>
              </button>
            ))}
          </div>
        ))}
        <button className="cov-download hard-save" onClick={send} disabled={!name.trim() || done === 0}>
          Save my rulings
        </button>
        {status && <p className="hard-status">{status}</p>}
      </aside>

      <section className="hard-main">
        <header>
          <h1 className="entry-title display">{current.question}</h1>
          <p className="cov-intro">
            {scene ? `${scene.match}. ${scene.what}.` : `Match ${current.match_id}, period ${current.period} at ${current.clock}.`}
            {scene?.detail && ` ${scene.detail}.`}
          </p>
        </header>

        <div className="hard-pitch">
          {scene ? (
            <Pitch scene={scene.scene} />
          ) : (
            <p className="note">{sceneError || 'Loading the moment…'}</p>
          )}
        </div>
        <p className="viewport-hint hard-hint">
          {scene
            ? `Blue is the team on the ball, attacking left to right. ${
                scene.players_shown ? `${scene.players_shown} players visible in StatsBomb's 360 frame.` : 'No 360 frame for this moment.'
              } StatsBomb event ${current.event_id}.`
            : `StatsBomb event ${current.event_id}.`}
        </p>

        <div className="hard-answer">
          <div className="view-toggle" role="group" aria-label="Your answer">
            {ANSWERS.map((a) => (
              <button key={a.value} aria-pressed={ruling?.answer === a.value} onClick={() => rule({ answer: a.value })}>
                {a.label}
              </button>
            ))}
          </div>
          <textarea
            value={ruling?.note ?? ''}
            onChange={(e) => rule({ note: e.target.value })}
            placeholder={ruling ? 'Why? Especially for ‘depends’: which definition, which threshold.' : 'Answer first, then add a note.'}
            aria-label="Note"
            disabled={!ruling}
            rows={2}
          />
        </div>

        {ruling ? (
          <div className="hard-readings">
            <h2 className="family-name">What each reading says</h2>
            <ul>
              {Object.entries(current.readings).map(([reading, says]) => (
                <li key={reading}>
                  <span className={`mark mark-${says ? 'done' : 'waiting'}`} aria-hidden="true" /> {reading}:{' '}
                  {says ? 'yes' : 'no'}
                </li>
              ))}
            </ul>
          </div>
        ) : (
          <p className="note">Answer first; then you’ll see what each reading says.</p>
        )}
      </section>
    </main>
  )
}
