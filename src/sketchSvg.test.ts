import { describe, expect, it } from 'vitest'
import type { LoadedScene } from './corpus'
import { escapeXml, sketchToSvg } from './sketchSvg'

const scene: LoadedScene = {
  caption: 'Two press the carrier & the ball <near> the line',
  markers: [
    { marker_id: 'p1', team: 'us', at: { x: 0.5, y: 0.5 }, label: 'presser "A"' },
    { marker_id: 'c', team: 'opponent', at: { x: 0.6, y: 0.5 } },
    { marker_id: 'b', team: 'ball', at: { x: 0.61, y: 0.5 } },
  ],
  arrows: [
    { arrow_id: 'run', kind: 'movement', from: { x: 0.5, y: 0.5 }, to: { x: 0.58, y: 0.5 }, order: 2 },
    { arrow_id: 'ball', kind: 'pass', from: { x: 0.6, y: 0.5 }, to: { x: 0.7, y: 0.3 }, order: 1 },
  ],
  zones: [{ zone_id: 'box', label: 'Trap', polygon: [{ x: 0, y: 0 }, { x: 0.2, y: 0 }, { x: 0.2, y: 0.3 }] }],
}

const count = (svg: string, tag: string) => (svg.match(new RegExp(`<${tag}[ >]`, 'g')) ?? []).length

describe('sketchToSvg', () => {
  it('draws every marker, arrow and zone', () => {
    const svg = sketchToSvg(scene, { id: 'test_entry', title: 'Test' })
    expect(svg.startsWith('<?xml')).toBe(true)
    expect(svg).toContain('xmlns="http://www.w3.org/2000/svg"')
    expect(svg).toContain('data-pattern-id="test_entry"')
    // 3 markers plus the centre circle
    expect(count(svg, 'circle')).toBe(4)
    expect(count(svg, 'line')).toBe(3)
    expect(count(svg, 'polygon')).toBe(1)
    expect(svg).toContain('marker-end="url(#head-pass)"')
    expect(svg).toContain('<title>Test</title>')
  })

  it('maps points onto the pitch the same way the plan view does', () => {
    const svg = sketchToSvg(scene)
    // x 0.5 -> 30 + 525, y 0.5 -> 30 + 340
    expect(svg).toContain('<circle cx="555" cy="370" r="16"')
  })

  it('escapes text', () => {
    const svg = sketchToSvg(scene)
    expect(svg).toContain('presser &quot;A&quot;')
    expect(svg).toContain('&amp; the ball &lt;near&gt;')
    expect(svg).not.toContain('<near>')
    expect(escapeXml('a<b>&"')).toBe('a&lt;b&gt;&amp;&quot;')
  })

  it('has a print version on white', () => {
    expect(sketchToSvg(scene, { theme: 'print' })).toContain('fill="#ffffff"')
    expect(sketchToSvg(scene)).not.toContain('fill="#ffffff"')
  })

  it('leaves room for the caption only when there is one', () => {
    const height = (svg: string) => Number(svg.match(/height="(\d+)"/)![1])
    expect(height(sketchToSvg({ ...scene, caption: '' }))).toBe(740)
    expect(height(sketchToSvg(scene))).toBeGreaterThan(740)
  })

  it('exports every sketch in the corpus', () => {
    const entries = Object.values(
      import.meta.glob<{ pattern_id: string; title: string; sketch: LoadedScene }>('../corpus/entries/*.json', {
        eager: true,
        import: 'default',
      }),
    )
    expect(entries.length).toBe(75)
    for (const entry of entries) {
      const sketch = { ...entry.sketch, arrows: entry.sketch.arrows ?? [], zones: entry.sketch.zones ?? [] }
      const svg = sketchToSvg(sketch, { id: entry.pattern_id, title: entry.title })
      expect(count(svg, 'circle')).toBe(sketch.markers.length + 1)
      expect(count(svg, 'g')).toBe(1 + sketch.markers.length + sketch.arrows.length + sketch.zones.length)
      expect(svg.match(/<g[ >]/g)!.length).toBe(svg.match(/<\/g>/g)!.length)
      expect(svg).not.toMatch(/NaN|undefined/)
    }
  })
})
