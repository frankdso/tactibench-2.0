import { useCallback, useEffect, useRef, useState } from 'react'
import { post } from '../api'

type Row = (number | null)[]

type Clip = {
  clip: string
  pattern: string
  hz: number
  window: [number, number]
  ball: Row[]
  us: Row[]
  opp: Row[]
  us_keeper: boolean[]
  opp_keeper: boolean[]
  holder: number[]
}

type ClipFile = {
  sample: string
  attribution: string
  definitions: Record<string, { title: string; text: string }>
  clips: Clip[]
}

type Answer = 'yes' | 'no' | 'unsure'

const LENGTH = 105
const WIDTH = 68
const ANSWERS: { value: Answer; key: string; label: string }[] = [
  { value: 'yes', key: 'y', label: 'Yes' },
  { value: 'no', key: 'n', label: 'No' },
  { value: 'unsure', key: 'u', label: 'Unsure' },
]

function labelKey(sample: string, rater: string) {
  return `tactibench.labels.${sample}.${rater}`
}

function storedLabels(sample: string, rater: string): Record<string, Answer> {
  if (!sample) return {}
  try {
    return JSON.parse(localStorage.getItem(labelKey(sample, rater)) ?? '{}')
  } catch {
    return {}
  }
}

export default function Verify() {
  const [data, setData] = useState<ClipFile | null>(null)
  const [error, setError] = useState('')
  const [rater, setRater] = useState(() => localStorage.getItem('tactibench.rater') ?? '')
  const [labels, setLabels] = useState<Record<string, Answer>>({})
  const [index, setIndex] = useState(0)
  const [frame, setFrame] = useState(0)
  const [playing, setPlaying] = useState(true)
  const [rate, setRate] = useState(1)

  useEffect(() => {
    fetch('/verify/clips.json')
      .then((r) => (r.ok ? r.json() : Promise.reject(new Error(`${r.status}`))))
      .then(setData)
      .catch(() => setError('No clips yet. Run: python -m tactibench sample'))
  }, [])

  const sample = data?.sample ?? ''

  useEffect(() => {
    localStorage.setItem('tactibench.rater', rater)
    setLabels(storedLabels(sample, rater))
  }, [rater, sample])

  const clip = data?.clips[index]
  const frames = clip?.ball.length ?? 0

  useEffect(() => {
    setFrame(0)
    setPlaying(true)
  }, [index])

  useEffect(() => {
    if (!clip || !playing) return
    const id = setInterval(() => {
      setFrame((f) => (f + 1 >= frames ? 0 : f + 1))
    }, 1000 / (clip.hz * rate))
    return () => clearInterval(id)
  }, [clip, playing, rate, frames])

  const answer = useCallback(
    (value: Answer) => {
      if (!clip || !rater.trim() || !data) return
      const next = { ...labels, [clip.clip]: value }
      setLabels(next)
      localStorage.setItem(labelKey(data.sample, rater), JSON.stringify(next))
      const after = data.clips.findIndex((c, i) => i > index && !next[c.clip])
      const first = data.clips.findIndex((c) => !next[c.clip])
      const target = after >= 0 ? after : first
      if (target >= 0) setIndex(target)
    },
    [clip, data, index, labels, rater],
  )

  useEffect(() => {
    function onKey(e: KeyboardEvent) {
      if (e.target instanceof HTMLInputElement) return
      const hit = ANSWERS.find((a) => a.key === e.key.toLowerCase())
      if (hit) answer(hit.value)
      else if (e.key === ' ') {
        e.preventDefault()
        setPlaying((p) => !p)
      } else if (e.key === 'r') setFrame(0)
      else if (e.key === 'ArrowRight' && data) setIndex((i) => Math.min(i + 1, data.clips.length - 1))
      else if (e.key === 'ArrowLeft') setIndex((i) => Math.max(i - 1, 0))
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [answer, data])

  const [sent, setSent] = useState('')

  async function sendLabels() {
    const reply = await post<{ labelled: number }>('/api/review/labels', {
      sample,
      rater: rater.trim(),
      exported_at: new Date().toISOString(),
      labels,
    })
    setSent(reply.ok ? `Sent ${reply.data.labelled} labels to results/tier_b/labels/.` : reply.message)
  }

  function exportLabels() {
    const blob = new Blob(
      [JSON.stringify({ sample, rater: rater.trim(), exported_at: new Date().toISOString(), labels }, null, 2)],
      { type: 'application/json' },
    )
    const link = document.createElement('a')
    link.href = URL.createObjectURL(blob)
    link.download = `${rater.trim().toLowerCase().replace(/\W+/g, '_')}.json`
    link.click()
  }

  if (error) return <main className="verify-empty">{error}</main>
  if (!data || !clip) return <main className="verify-empty">Loading clips…</main>

  const done = data.clips.filter((c) => labels[c.clip]).length
  const definition = data.definitions[clip.pattern]
  const inWindow = frame >= clip.window[0] && frame <= clip.window[1]

  return (
    <main className="verify">
      <aside className="verify-list">
        <label className="verify-rater">
          Your name
          <input value={rater} onChange={(e) => setRater(e.target.value)} placeholder="e.g. Francis" />
        </label>
        <p className="verify-progress">
          {done} of {data.clips.length} labelled
        </p>
        <ol>
          {data.clips.map((c, i) => (
            <li key={c.clip}>
              <button className={i === index ? 'active' : ''} onClick={() => setIndex(i)}>
                <span>{c.clip}</span>
                <span className="verify-title">{data.definitions[c.pattern].title}</span>
                <span className={`verify-mark ${labels[c.clip] ?? ''}`}>{labels[c.clip] ?? '·'}</span>
              </button>
            </li>
          ))}
        </ol>
        <button className="verify-export" onClick={sendLabels} disabled={!rater.trim() || done === 0}>
          Send my labels
        </button>
        <button className="verify-export verify-export-quiet" onClick={exportLabels} disabled={!rater.trim() || done === 0}>
          Export as a file
        </button>
        {sent && <p className="verify-sent">{sent}</p>}
      </aside>

      <section className="verify-main">
        <header>
          <p className="verify-eyebrow">
            Clip {clip.clip} · blue attacks left to right
          </p>
          <h1>Is this {definition.title.toLowerCase()}?</h1>
          <p className="verify-definition">{definition.text}</p>
        </header>

        <PitchView clip={clip} frame={frame} inWindow={inWindow} />

        <div className="verify-timeline">
          <button onClick={() => setPlaying((p) => !p)}>{playing ? 'Pause' : 'Play'}</button>
          <div className="verify-track">
            <div
              className="verify-window"
              style={{
                left: `${(clip.window[0] / frames) * 100}%`,
                width: `${((clip.window[1] - clip.window[0] + 1) / frames) * 100}%`,
              }}
            />
            <input
              type="range"
              min={0}
              max={frames - 1}
              value={frame}
              onChange={(e) => {
                setPlaying(false)
                setFrame(Number(e.target.value))
              }}
            />
          </div>
          <button onClick={() => setRate((r) => (r === 1 ? 2 : r === 2 ? 0.5 : 1))}>{rate}×</button>
        </div>

        <div className="verify-answers">
          {ANSWERS.map((a) => (
            <button
              key={a.value}
              className={labels[clip.clip] === a.value ? 'chosen' : ''}
              onClick={() => answer(a.value)}
              disabled={!rater.trim()}
            >
              {a.label} <kbd>{a.key.toUpperCase()}</kbd>
            </button>
          ))}
        </div>
        {!rater.trim() && <p className="verify-hint">Type your name on the left before labelling.</p>}
        <p className="verify-hint">
          Space plays or pauses, R restarts, arrows move between clips. The shaded part of the timeline is the
          window the rule picked; judge whether the pattern happens there.
        </p>
        <p className="verify-attribution">{data.attribution}</p>
      </section>
    </main>
  )
}

function PitchView({ clip, frame, inWindow }: { clip: Clip; frame: number; inWindow: boolean }) {
  const canvas = useRef<HTMLCanvasElement>(null)

  useEffect(() => {
    const el = canvas.current
    if (!el) return
    const ctx = el.getContext('2d')!
    const scale = el.width / (LENGTH + 6)
    const px = (x: number) => (x + 3) * scale
    const py = (y: number) => (WIDTH + 3 - y) * scale
    const css = getComputedStyle(document.documentElement)

    ctx.fillStyle = css.getPropertyValue('--turf-deep')
    ctx.fillRect(0, 0, el.width, el.height)
    ctx.strokeStyle = inWindow ? 'rgba(242,247,244,0.55)' : 'rgba(242,247,244,0.28)'
    ctx.lineWidth = 1.5
    ctx.strokeRect(px(0), py(WIDTH), LENGTH * scale, WIDTH * scale)
    line(ctx, px(LENGTH / 2), py(0), px(LENGTH / 2), py(WIDTH))
    ctx.beginPath()
    ctx.arc(px(LENGTH / 2), py(WIDTH / 2), 9.15 * scale, 0, Math.PI * 2)
    ctx.stroke()
    for (const end of [0, LENGTH]) {
      const dir = end === 0 ? 1 : -1
      for (const [depth, half] of [[16.5, 20.16], [5.5, 9.16]]) {
        ctx.strokeRect(Math.min(px(end), px(end + dir * depth)), py(WIDTH / 2 + half), depth * scale, half * 2 * scale)
      }
    }

    const trail = Math.max(0, frame - clip.hz * 2)
    ctx.strokeStyle = 'rgba(242,247,244,0.35)'
    ctx.beginPath()
    for (let f = trail; f <= frame; f++) {
      const [x, y] = clip.ball[f]
      if (x == null || y == null) continue
      if (f === trail) ctx.moveTo(px(x), py(y))
      else ctx.lineTo(px(x), py(y))
    }
    ctx.stroke()

    drawTeam(ctx, clip.us[frame], clip.us_keeper, css.getPropertyValue('--us'), px, py, scale)
    drawTeam(ctx, clip.opp[frame], clip.opp_keeper, css.getPropertyValue('--them'), px, py, scale)

    const [bx, by] = clip.ball[frame]
    if (bx != null && by != null) {
      ctx.fillStyle = css.getPropertyValue('--ball')
      ctx.beginPath()
      ctx.arc(px(bx), py(by), 0.75 * scale, 0, Math.PI * 2)
      ctx.fill()
    }

    const holder = clip.holder[frame]
    ctx.fillStyle = 'rgba(242,247,244,0.7)'
    ctx.font = `${Math.round(scale * 2)}px Archivo, sans-serif`
    const status = holder === 1 ? 'blue in possession' : holder === -1 ? 'red in possession' : 'ball dead'
    ctx.fillText(`${(frame / clip.hz).toFixed(1)} s · ${status}${inWindow ? ' · in window' : ''}`, px(0), py(WIDTH) - scale)
  }, [clip, frame, inWindow])

  return <canvas ref={canvas} className="verify-pitch" width={1110} height={784} />
}

function line(ctx: CanvasRenderingContext2D, x1: number, y1: number, x2: number, y2: number) {
  ctx.beginPath()
  ctx.moveTo(x1, y1)
  ctx.lineTo(x2, y2)
  ctx.stroke()
}

function drawTeam(
  ctx: CanvasRenderingContext2D,
  row: Row,
  keepers: boolean[],
  colour: string,
  px: (x: number) => number,
  py: (y: number) => number,
  scale: number,
) {
  for (let i = 0; i < keepers.length; i++) {
    const x = row[i * 2]
    const y = row[i * 2 + 1]
    if (x == null || y == null) continue
    ctx.beginPath()
    ctx.arc(px(x), py(y), 1.1 * scale, 0, Math.PI * 2)
    if (keepers[i]) {
      ctx.strokeStyle = colour
      ctx.lineWidth = 2
      ctx.stroke()
    } else {
      ctx.fillStyle = colour
      ctx.fill()
    }
  }
}
