import { describe, expect, it } from 'vitest'
import { card } from './Card'

describe('benchmark card page data', () => {
  it('loads the card the python side wrote', () => {
    expect(card?.name).toBe('TactiBench')
    const ids = card!.sections.map((s) => s.id)
    expect(new Set(ids).size).toBe(ids.length)
    expect(ids).toContain('limits')
  })

  it('every table row has a cell per column', () => {
    for (const s of card!.sections) {
      if (!s.table) continue
      for (const row of s.table.rows) expect(row).toHaveLength(s.table.columns.length)
    }
  })
})
