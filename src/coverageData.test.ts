import { describe, expect, it } from 'vitest'
import { csv, data, filter, funnel, matrix, origin, review, scored, sorted } from './coverageData'

const rows = matrix!.rows
const row = (id: string) => rows.find((r) => r.pattern_id === id)!
const ALL = { tier: 'all', family: 'all', runs: 'all', text: '' } as const

describe('coverage page data', () => {
  it('loads the matrix and the csv', () => {
    expect(rows).toHaveLength(60)
    expect(csv.trim().split('\n')).toHaveLength(61)
  })

  it('totals match the python totals', () => {
    const f = funnel(rows)
    const t = matrix!.totals as Record<string, any>
    expect(f.tactics).toBe(40)
    expect(f.runs).toBe(t.query_status.executed)
    expect(f.scored).toBe(8)
    expect(f.clips).toBe(t.review_clips)
    expect(f.audited).toBe(t.phrasings_audited)
  })

  it('describes where a definition comes from and what it reads', () => {
    expect(origin(row('counterpress'))).toBe('Provider')
    expect(origin(row('wall_pass'))).toBe('Ours')
    expect(origin(row('cross_event_based'))).toBe('Academic, Provider + ours')
    expect(data(row('through_ball'))).toBe('Events + 360 frames, StatsBomb')
    expect(data(row('high_press'))).toBe('Tracking, IDSSE')
    expect(data(row('big_chance_opta'))).toBe('Nothing usable')
  })

  it('shows held-out scores only for tier A', () => {
    expect(scored(row('through_ball'))).toHaveLength(2)
    expect(scored(row('wall_pass'))).toEqual([])
    expect(review(row('high_press'))).toMatch(/clips, unlabelled$/)
    expect(review(row('wall_pass'))).toBeNull()
  })

  it('filters and sorts', () => {
    expect(filter(rows, { ...ALL, tier: 'A' })).toHaveLength(8)
    expect(filter(rows, { ...ALL, runs: 'no' }).every((r) => r.query_status !== 'executed')).toBe(true)
    expect(filter(rows, { ...ALL, text: 'CROSS' }).length).toBe(5)
    const order = sorted(rows).map((r) => r.tier)
    expect(order.indexOf('B')).toBeGreaterThan(order.lastIndexOf('A'))
    expect(order.indexOf('C')).toBeGreaterThan(order.lastIndexOf('B'))
  })
})
