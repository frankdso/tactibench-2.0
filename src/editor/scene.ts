/**
 * Pure operations on a sketch scene.
 *
 * Every function returns a new scene; nothing mutates. Two rules from the
 * schema are maintained here rather than left for the validator to reject
 * after the fact, because the editor can simply never produce the broken
 * state: coordinates stay inside the pitch, and an arrow bound to a marker
 * starts at that marker.
 */

import type { Arrow, MarkerTeam, PlayerMarker, Point, Zone } from '../corpus'

/**
 * A scene mid-edit.
 *
 * The generated types make `markers` a non-empty tuple, because the schema
 * requires at least one. While editing that is transiently false — you delete
 * the last marker before placing the next — so the editor works in plain
 * arrays and lets the validator enforce the real rule on save. A LoadedScene
 * is assignable to this, so nothing converts on the way in.
 */
export interface EditableZone extends Omit<Zone, 'polygon'> {
  /** The schema requires at least three points; a zone mid-draw may have fewer. */
  polygon: Point[]
}

export interface EditableScene {
  markers: PlayerMarker[]
  arrows: Arrow[]
  zones: EditableZone[]
  caption?: string | null
}

export type Selection =
  | { kind: 'marker'; id: string }
  | { kind: 'arrow'; id: string; end?: 'from' | 'to' }
  | { kind: 'zone'; id: string }

export type ArrowKind = Arrow['kind']

/** The precision sketches are written at - see COORDINATE_PLACES in serialise.py. */
const PLACES = 3
const SCALE = 10 ** PLACES

const clamp = (value: number) =>
  Math.round(Math.min(1, Math.max(0, value)) * SCALE) / SCALE

export function clampPoint(point: Point): Point {
  // Rounded here, not only on save, so the scene in memory is what a save
  // would write. Otherwise dragging a token a hundredth of a pixel marks the
  // entry dirty for a change that rounds away, and accumulated float noise
  // drifts a bound arrow off the marker it is pinned to.
  return { x: clamp(point.x), y: clamp(point.y) }
}

const same = (a: Point, b: Point) => a.x === b.x && a.y === b.y

/** A readable id that stays unique within the scene. */
function uniqueId(prefix: string, taken: Set<string>): string {
  for (let n = 1; ; n += 1) {
    const candidate = `${prefix}_${n}`
    if (!taken.has(candidate)) return candidate
  }
}

export function nextArrowOrder(scene: EditableScene): number {
  const orders = scene.arrows
    .map((a) => a.order)
    .filter((o): o is number => typeof o === 'number')
  // Orders are not unique — simultaneous actions share one — so this is the
  // next step in the sequence, not a next free slot.
  return orders.length ? Math.max(...orders) + 1 : 1
}

export function moveMarker(scene: EditableScene, markerId: string, to: Point): EditableScene {
  const at = clampPoint(to)
  return {
    ...scene,
    markers: scene.markers.map((m) => (m.marker_id === markerId ? { ...m, at } : m)),
    // An arrow bound to this marker travels with it. Leaving it behind would
    // produce a sketch the validator rejects and a picture that lies.
    arrows: scene.arrows.map((a) => (a.marker_id === markerId ? { ...a, from: at } : a)),
  }
}

export function addMarker(scene: EditableScene, team: MarkerTeam, at: Point): EditableScene {
  const taken = new Set(scene.markers.map((m) => m.marker_id))
  const marker: PlayerMarker = {
    marker_id: uniqueId(team === 'ball' ? 'ball' : `${team}_player`, taken),
    team,
    at: clampPoint(at),
  }
  return { ...scene, markers: [...scene.markers, marker] }
}

/**
 * The shortest arrow worth drawing, in normalised units.
 *
 * About a token's width. Anything shorter is a click that missed, and it
 * would be invisible on the pitch — findable only by reading the JSON.
 */
export const MIN_ARROW_LENGTH = 0.012

export function addArrow(
  scene: EditableScene,
  kind: ArrowKind,
  from: Point,
  to: Point,
  markerId: string | null,
): EditableScene {
  const bound = markerId ? scene.markers.find((m) => m.marker_id === markerId) : undefined
  const start = bound ? bound.at : clampPoint(from)
  const end = clampPoint(to)
  if (Math.hypot(end.x - start.x, end.y - start.y) < MIN_ARROW_LENGTH) return scene
  const arrow: Arrow = {
    arrow_id: uniqueId(kind, new Set(scene.arrows.map((a) => a.arrow_id))),
    kind,
    // A bound arrow starts at its marker, not wherever the drag began.
    from: start,
    to: end,
    marker_id: bound ? bound.marker_id : null,
    order: nextArrowOrder(scene),
  }
  return { ...scene, arrows: [...scene.arrows, arrow] }
}

export function moveArrowEnd(
  scene: EditableScene,
  arrowId: string,
  end: 'from' | 'to',
  to: Point,
): EditableScene {
  return {
    ...scene,
    arrows: scene.arrows.map((a) => {
      if (a.arrow_id !== arrowId) return a
      // The bound start belongs to the marker; move the marker instead.
      if (end === 'from' && a.marker_id) return a
      return { ...a, [end]: clampPoint(to) }
    }),
  }
}

export function addZone(scene: EditableScene, a: Point, b: Point): EditableScene {
  const left = Math.min(a.x, b.x)
  const right = Math.max(a.x, b.x)
  const top = Math.min(a.y, b.y)
  const bottom = Math.max(a.y, b.y)
  // A click without a drag is not a zone.
  if (left === right || top === bottom) return scene

  const zone: EditableZone = {
    zone_id: uniqueId('zone', new Set(scene.zones.map((z) => z.zone_id))),
    label: 'new zone',
    polygon: [
      clampPoint({ x: left, y: top }),
      clampPoint({ x: right, y: top }),
      clampPoint({ x: right, y: bottom }),
      clampPoint({ x: left, y: bottom }),
    ],
  }
  return { ...scene, zones: [...scene.zones, zone] }
}

export function translate(
  scene: EditableScene,
  selection: Selection,
  delta: Point,
): EditableScene {
  const shift = (p: Point) => clampPoint({ x: p.x + delta.x, y: p.y + delta.y })

  if (selection.kind === 'marker') {
    const marker = scene.markers.find((m) => m.marker_id === selection.id)
    return marker ? moveMarker(scene, selection.id, shift(marker.at)) : scene
  }
  if (selection.kind === 'zone') {
    return {
      ...scene,
      zones: scene.zones.map((z) =>
        z.zone_id === selection.id ? { ...z, polygon: z.polygon.map(shift) } : z,
      ),
    }
  }
  return {
    ...scene,
    arrows: scene.arrows.map((a) => {
      if (a.arrow_id !== selection.id) return a
      // A bound arrow is anchored; translating it would break the binding.
      if (a.marker_id) return a
      return { ...a, from: shift(a.from), to: shift(a.to) }
    }),
  }
}

export function remove(scene: EditableScene, selection: Selection): EditableScene {
  if (selection.kind === 'marker') {
    return {
      ...scene,
      markers: scene.markers.filter((m) => m.marker_id !== selection.id),
      // An arrow bound to a marker that no longer exists has nothing to start
      // from, so it goes with it.
      arrows: scene.arrows.filter((a) => a.marker_id !== selection.id),
    }
  }
  if (selection.kind === 'arrow') {
    return { ...scene, arrows: scene.arrows.filter((a) => a.arrow_id !== selection.id) }
  }
  return { ...scene, zones: scene.zones.filter((z) => z.zone_id !== selection.id) }
}

export function updateElement(
  scene: EditableScene,
  selection: Selection,
  patch: Record<string, unknown>,
): EditableScene {
  if (selection.kind === 'marker') {
    return {
      ...scene,
      markers: scene.markers.map((m) =>
        m.marker_id === selection.id ? ({ ...m, ...patch } as PlayerMarker) : m,
      ),
    }
  }
  if (selection.kind === 'arrow') {
    return {
      ...scene,
      arrows: scene.arrows.map((a) =>
        a.arrow_id === selection.id ? ({ ...a, ...patch } as Arrow) : a,
      ),
    }
  }
  return {
    ...scene,
    zones: scene.zones.map((z) =>
      z.zone_id === selection.id ? ({ ...z, ...patch } as Zone) : z,
    ),
  }
}

/** Exported for the renderers, which must agree on what "at the marker" means. */
export const pointsMatch = same
