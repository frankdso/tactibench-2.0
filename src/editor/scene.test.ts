import { describe, expect, it } from 'vitest'
import type { LoadedScene } from '../corpus'
import {
  addArrow,
  addMarker,
  addZone,
  clampPoint,
  moveArrowEnd,
  moveMarker,
  nextArrowOrder,
  remove,
  translate,
  updateElement,
} from './scene'

const scene = (): LoadedScene => ({
  markers: [
    { marker_id: 'presser_1', team: 'us', at: { x: 0.5, y: 0.5 }, number: 8 },
    { marker_id: 'carrier', team: 'opponent', at: { x: 0.6, y: 0.5 } },
  ],
  arrows: [
    {
      arrow_id: 'run_a',
      kind: 'movement',
      from: { x: 0.5, y: 0.5 },
      to: { x: 0.58, y: 0.5 },
      marker_id: 'presser_1',
      order: 1,
    },
    {
      arrow_id: 'run_b',
      kind: 'movement',
      from: { x: 0.5, y: 0.5 },
      to: { x: 0.55, y: 0.6 },
      marker_id: 'presser_1',
      order: 1,
    },
    {
      arrow_id: 'loose',
      kind: 'pass',
      from: { x: 0.2, y: 0.2 },
      to: { x: 0.3, y: 0.3 },
      marker_id: null,
      order: 2,
    },
  ],
  zones: [],
  caption: null,
})

describe('moveMarker', () => {
  it('moves the bound end of every arrow on that marker', () => {
    const next = moveMarker(scene(), 'presser_1', { x: 0.1, y: 0.2 })
    expect(next.arrows[0].from).toEqual({ x: 0.1, y: 0.2 })
    expect(next.arrows[1].from).toEqual({ x: 0.1, y: 0.2 })
  })

  it('leaves unbound arrows alone', () => {
    const next = moveMarker(scene(), 'presser_1', { x: 0.1, y: 0.2 })
    expect(next.arrows[2].from).toEqual({ x: 0.2, y: 0.2 })
  })

  it('does not mutate the scene it was given', () => {
    const before = scene()
    moveMarker(before, 'presser_1', { x: 0.1, y: 0.2 })
    expect(before.markers[0].at).toEqual({ x: 0.5, y: 0.5 })
  })

  it('clamps a marker dropped outside the pitch', () => {
    const next = moveMarker(scene(), 'presser_1', { x: 1.4, y: -0.3 })
    expect(next.markers[0].at).toEqual({ x: 1, y: 0 })
    expect(next.arrows[0].from).toEqual({ x: 1, y: 0 })
  })
})

describe('addMarker', () => {
  it('gives the new marker a unique id', () => {
    const next = addMarker(scene(), 'us', { x: 0.3, y: 0.3 })
    const ids = next.markers.map((m) => m.marker_id)
    expect(new Set(ids).size).toBe(ids.length)
  })

  it('clamps the position', () => {
    const next = addMarker(scene(), 'us', { x: -1, y: 2 })
    expect(next.markers.at(-1)?.at).toEqual({ x: 0, y: 1 })
  })
})

describe('addArrow', () => {
  it('binds a new arrow to the marker it started on', () => {
    const next = addArrow(scene(), 'pass', { x: 0.5, y: 0.5 }, { x: 0.9, y: 0.9 }, 'presser_1')
    const added = next.arrows.at(-1)
    expect(added?.marker_id).toBe('presser_1')
  })

  it('starts a bound arrow exactly at its marker', () => {
    const next = addArrow(scene(), 'pass', { x: 0.51, y: 0.49 }, { x: 0.9, y: 0.9 }, 'presser_1')
    expect(next.arrows.at(-1)?.from).toEqual({ x: 0.5, y: 0.5 })
  })

  it('gives a new arrow max(order) + 1', () => {
    const next = addArrow(scene(), 'pass', { x: 0.1, y: 0.1 }, { x: 0.2, y: 0.2 }, null)
    expect(next.arrows.at(-1)?.order).toBe(3)
  })
})

describe('nextArrowOrder', () => {
  it('allows two arrows to share an order', () => {
    const existing = scene()
    expect(existing.arrows[0].order).toBe(existing.arrows[1].order)
    expect(nextArrowOrder(existing)).toBe(3)
  })

  it('starts at 1 on an empty scene', () => {
    expect(nextArrowOrder({ ...scene(), arrows: [] })).toBe(1)
  })
})

describe('moveArrowEnd', () => {
  it('moves an unbound end', () => {
    const next = moveArrowEnd(scene(), 'loose', 'to', { x: 0.7, y: 0.7 })
    expect(next.arrows[2].to).toEqual({ x: 0.7, y: 0.7 })
  })

  it('refuses to drag a bound start away from its marker', () => {
    const next = moveArrowEnd(scene(), 'run_a', 'from', { x: 0.9, y: 0.9 })
    expect(next.arrows[0].from).toEqual({ x: 0.5, y: 0.5 })
  })
})

describe('addZone', () => {
  it('normalises a zone drawn right-to-left into TL, TR, BR, BL order', () => {
    const next = addZone(scene(), { x: 0.8, y: 0.7 }, { x: 0.4, y: 0.2 })
    expect(next.zones[0].polygon).toEqual([
      { x: 0.4, y: 0.2 },
      { x: 0.8, y: 0.2 },
      { x: 0.8, y: 0.7 },
      { x: 0.4, y: 0.7 },
    ])
  })

  it('refuses a zero-area zone', () => {
    const before = scene()
    expect(addZone(before, { x: 0.4, y: 0.4 }, { x: 0.4, y: 0.4 }).zones).toHaveLength(0)
  })
})

describe('translate', () => {
  it('moves a zone as a whole', () => {
    const withZone = addZone(scene(), { x: 0.1, y: 0.1 }, { x: 0.3, y: 0.3 })
    const id = withZone.zones[0].zone_id
    const next = translate(withZone, { kind: 'zone', id }, { x: 0.1, y: 0 })
    expect(next.zones[0].polygon[0]).toEqual({ x: 0.2, y: 0.1 })
  })

  it('moves an unbound arrow as a whole', () => {
    const next = translate(scene(), { kind: 'arrow', id: 'loose' }, { x: 0.1, y: 0.1 })
    expect(next.arrows[2].from).toEqual({ x: 0.3, y: 0.3 })
    expect(next.arrows[2].to).toEqual({ x: 0.4, y: 0.4 })
  })
})

describe('remove', () => {
  it('removing a marker also removes arrows bound to it', () => {
    const next = remove(scene(), { kind: 'marker', id: 'presser_1' })
    expect(next.markers.map((m) => m.marker_id)).toEqual(['carrier'])
    expect(next.arrows.map((a) => a.arrow_id)).toEqual(['loose'])
  })
})

describe('updateElement', () => {
  it('patches a marker field', () => {
    const next = updateElement(scene(), { kind: 'marker', id: 'presser_1' }, { number: 10 })
    expect(next.markers[0].number).toBe(10)
  })
})

describe('clampPoint', () => {
  it('keeps a point inside the pitch', () => {
    expect(clampPoint({ x: -0.2, y: 1.5 })).toEqual({ x: 0, y: 1 })
  })
})

describe('addArrow (degenerate)', () => {
  it('refuses a zero-length arrow', () => {
    // A click with the Arrow tool. The result would be invisible on the pitch
    // and findable only by reading the JSON.
    const before = scene()
    const next = addArrow(before, 'movement', { x: 0.4, y: 0.4 }, { x: 0.4, y: 0.4 }, null)
    expect(next.arrows).toHaveLength(before.arrows.length)
  })

  it('refuses an arrow shorter than a token is wide', () => {
    const before = scene()
    const next = addArrow(before, 'movement', { x: 0.4, y: 0.4 }, { x: 0.402, y: 0.4 }, null)
    expect(next.arrows).toHaveLength(before.arrows.length)
  })

  it('keeps an arrow that actually goes somewhere', () => {
    const before = scene()
    const next = addArrow(before, 'movement', { x: 0.4, y: 0.4 }, { x: 0.6, y: 0.5 }, null)
    expect(next.arrows).toHaveLength(before.arrows.length + 1)
  })
})
