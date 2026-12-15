import { describe, expect, it } from 'vitest'
import { saveSketch } from './save'

describe('saveSketch', () => {
  it('never reports a save that did not happen', async () => {
    const out = await saveSketch('counterpress', { markers: [] }, null)
    expect(out.ok).toBe(false)
    expect(out.entryFindings[0].message).toMatch(/not wired up/)
  })
})
