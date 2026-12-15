/**
 * Turning pointer positions into sketch coordinates, and back into a selection.
 *
 * This is why editing happens in Plan view: top-down, a pointer maps straight
 * onto the normalised coordinates that get saved, with no camera in the way.
 */

import type { Point } from '../corpus'
import { clampPoint, type EditableScene, type Selection } from './scene'

/**
 * How close a pointer must be to grab something, in normalised units.
 *
 * A token is drawn at 16px on a ~1050px-wide pitch, so this is a little
 * larger than the token itself — close enough to feel forgiving, small enough
 * that two players a metre apart stay separately grabbable.
 */
export const GRAB_RADIUS = 0.022

/** Pitch geometry, shared with EditablePitch and Pitch. */
export const PITCH_W = 1050
export const PITCH_H = 680
export const MARGIN = 30

/**
 * SVG user-space coordinates to normalised pitch coordinates.
 *
 * Takes user space, not client space. The pitch preserves its aspect ratio and
 * so letterboxes inside its element, which means the element's bounding box is
 * not the pitch: mapping from it offsets every pointer position, and a drag
 * grabs whatever happens to be under the wrong spot. Callers convert client to
 * user space with the SVG's own `getScreenCTM().inverse()`, which accounts for
 * letterboxing, scaling and scroll in one step.
 */
export function fromUserSpace(user: { x: number; y: number }): Point {
  return clampPoint({
    x: (user.x - MARGIN) / PITCH_W,
    y: (user.y - MARGIN) / PITCH_H,
  })
}

const distance = (a: Point, b: Point) => Math.hypot(a.x - b.x, a.y - b.y)

/** Ray casting: a point is inside when a ray crosses the edges an odd number of times. */
function insidePolygon(point: Point, polygon: Point[]): boolean {
  let inside = false
  for (let i = 0, j = polygon.length - 1; i < polygon.length; j = i, i += 1) {
    const a = polygon[i]
    const b = polygon[j]
    const straddles = a.y > point.y !== b.y > point.y
    if (
      straddles &&
      point.x < ((b.x - a.x) * (point.y - a.y)) / (b.y - a.y) + a.x
    ) {
      inside = !inside
    }
  }
  return inside
}

/** Coincident targets are a tie; anything further apart than this is not. */
const TIE = 1e-6

/**
 * What the pointer is over.
 *
 * Nearest wins, not category. Priority by category meant a pass arrow ending
 * two centimetres from a player stole the grab from the player itself, which
 * is not what anyone aiming at the player intended. Only an exact tie — an
 * arrowhead sitting on its target — goes to the arrow, because the arrow is
 * the smaller thing and the marker can still be grabbed from any other side.
 *
 * Zones come last and by containment: a zone covers whatever stands in it, so
 * it can only be the answer when nothing smaller is in range.
 */
export function hitTest(scene: EditableScene, point: Point): Selection | null {
  const candidates: { selection: Selection; distance: number; arrow: boolean }[] = []
  const consider = (selection: Selection, at: Point, arrow: boolean) => {
    const d = distance(point, at)
    if (d <= GRAB_RADIUS) candidates.push({ selection, distance: d, arrow })
  }

  for (const arrow of scene.arrows) {
    // A bound start belongs to its marker, so only the free end is grabbable.
    if (!arrow.marker_id) {
      consider({ kind: 'arrow', id: arrow.arrow_id, end: 'from' }, arrow.from, true)
    }
    consider({ kind: 'arrow', id: arrow.arrow_id, end: 'to' }, arrow.to, true)
  }
  for (const marker of scene.markers) {
    consider({ kind: 'marker', id: marker.marker_id }, marker.at, false)
  }

  if (candidates.length) {
    candidates.sort(
      (a, b) =>
        Math.abs(a.distance - b.distance) > TIE
          ? a.distance - b.distance
          : Number(b.arrow) - Number(a.arrow),
    )
    return candidates[0].selection
  }

  for (const zone of scene.zones) {
    if (insidePolygon(point, zone.polygon)) {
      return { kind: 'zone', id: zone.zone_id }
    }
  }
  return null
}
