import { describe, expect, it } from 'vitest'
import type { EditableScene } from './scene'
import { fromUserSpace, GRAB_RADIUS, hitTest, MARGIN, PITCH_H, PITCH_W } from './geometry'

const scene = (): EditableScene => ({
  markers: [
    { marker_id: 'a', team: 'us', at: { x: 0.2, y: 0.2 } },
    { marker_id: 'b', team: 'opponent', at: { x: 0.8, y: 0.8 } },
  ],
  arrows: [
    {
      arrow_id: 'loose',
      kind: 'pass',
      from: { x: 0.5, y: 0.5 },
      to: { x: 0.2, y: 0.2 },
      marker_id: null,
      order: 1,
    },
  ],
  zones: [
    {
      zone_id: 'box',
      label: 'box',
      polygon: [
        { x: 0.6, y: 0.1 },
        { x: 0.95, y: 0.1 },
        { x: 0.95, y: 0.4 },
        { x: 0.6, y: 0.4 },
      ],
    },
  ],
  caption: null,
})

describe('fromUserSpace', () => {
  it('maps the centre of the pitch to 0.5, 0.5', () => {
    expect(
      fromUserSpace({ x: MARGIN + PITCH_W / 2, y: MARGIN + PITCH_H / 2 }),
    ).toEqual({ x: 0.5, y: 0.5 })
  })

  it('maps the pitch origin to 0, 0', () => {
    expect(fromUserSpace({ x: MARGIN, y: MARGIN })).toEqual({ x: 0, y: 0 })
  })

  it('maps the far corner to 1, 1', () => {
    expect(fromUserSpace({ x: MARGIN + PITCH_W, y: MARGIN + PITCH_H })).toEqual({
      x: 1,
      y: 1,
    })
  })

  it('clamps a pointer dragged off the pitch', () => {
    expect(fromUserSpace({ x: -400, y: 99999 })).toEqual({ x: 0, y: 1 })
  })
})

describe('hitTest', () => {
  it('hits a marker within the grab radius', () => {
    // Marker b, away from any arrow endpoint, so only the marker is in range.
    expect(hitTest(scene(), { x: 0.8 + GRAB_RADIUS / 2, y: 0.8 })).toEqual({
      kind: 'marker',
      id: 'b',
    })
  })

  it('misses a marker just outside the grab radius', () => {
    expect(hitTest(scene(), { x: 0.8 + GRAB_RADIUS * 1.5, y: 0.8 })).toBeNull()
  })

  it('returns null on empty turf', () => {
    expect(hitTest(scene(), { x: 0.45, y: 0.9 })).toBeNull()
  })

  it('prefers an arrow endpoint sitting exactly on a marker', () => {
    // The loose arrow's `to` sits exactly on marker a. The arrow is the
    // smaller target, and the marker is still grabbable from any other side.
    expect(hitTest(scene(), { x: 0.2, y: 0.2 })).toEqual({
      kind: 'arrow',
      id: 'loose',
      end: 'to',
    })
  })

  it('prefers a nearer marker over a further arrow endpoint', () => {
    // A pass ending close to a player must not steal the grab from the player.
    const near = scene()
    near.markers.push({ marker_id: 'target', team: 'us', at: { x: 0.5, y: 0.52 } })
    near.arrows[0].to = { x: 0.5, y: 0.5 }
    expect(hitTest(near, { x: 0.5, y: 0.521 })).toEqual({
      kind: 'marker',
      id: 'target',
    })
  })

  it('hits the nearest marker when two are in range', () => {
    const crowded = scene()
    crowded.markers.push({ marker_id: 'c', team: 'us', at: { x: 0.23, y: 0.2 } })
    expect(hitTest(crowded, { x: 0.225, y: 0.2 })?.id).toBe('c')
  })

  it('hits a zone only inside its polygon', () => {
    expect(hitTest(scene(), { x: 0.8, y: 0.25 })).toEqual({ kind: 'zone', id: 'box' })
    expect(hitTest(scene(), { x: 0.5, y: 0.25 })).toBeNull()
  })

  it('prefers a marker over a zone it stands in', () => {
    const inZone = scene()
    inZone.markers.push({ marker_id: 'inside', team: 'us', at: { x: 0.8, y: 0.25 } })
    expect(hitTest(inZone, { x: 0.8, y: 0.25 })).toEqual({ kind: 'marker', id: 'inside' })
  })
})
