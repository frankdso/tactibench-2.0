/**
 * The plan view, with handles.
 *
 * Geometry matches `Pitch.tsx` and `tools/src/tactibench/svg.py` — three
 * renderers of one scene format. What this adds is pointer handling: drag a
 * token, drag an arrow's free end, drag out a new zone.
 */

import { useRef, useState } from 'react'
import type { Point } from '../corpus'
import {
  CAPTION_WIDTH,
  LABEL_LINE_HEIGHT,
  MARGIN,
  PitchMarkings,
  PITCH_H,
  PITCH_W,
  px,
  TEAM_COLOUR,
  wrapCaption,
  zoneLabelPositions,
} from '../pitchGeometry'
import { fromUserSpace, GRAB_RADIUS, hitTest } from './geometry'
import {
  addArrow,
  addMarker,
  addZone,
  moveArrowEnd,
  moveMarker,
  remove,
  translate,
  type EditableScene,
  type Selection,
} from './scene'
import type { Tool } from './tools'

interface Drag {
  selection: Selection
  moved: boolean
  /** The last pointer position, so a translation is incremental. */
  origin: Point
}

export default function EditablePitch({
  scene,
  tool,
  selection,
  onSelect,
  onSceneChange,
}: {
  scene: EditableScene
  tool: Tool
  selection: Selection | null
  onSelect: (selection: Selection | null) => void
  onSceneChange: (scene: EditableScene, commit: boolean) => void
}) {
  const svgRef = useRef<SVGSVGElement>(null)
  // A ref, not state: an in-flight drag draws nothing of its own, and reading
  // it from state means the first pointermove after pointerdown sees the
  // previous render's null and drops the gesture.
  const dragRef = useRef<Drag | null>(null)
  const [pending, setPending] = useState<{ from: Point; to: Point } | null>(null)

  const pointAt = (event: React.PointerEvent): Point => {
    const svg = svgRef.current
    const ctm = svg?.getScreenCTM()
    if (!svg || !ctm) return { x: 0, y: 0 }
    const point = svg.createSVGPoint()
    point.x = event.clientX
    point.y = event.clientY
    return fromUserSpace(point.matrixTransform(ctm.inverse()))
  }

  const onPointerDown = (event: React.PointerEvent) => {
    const point = pointAt(event)
    // Capture on the svg, not the node under the pointer: React replaces
    // child nodes as the scene re-renders, which silently drops the capture
    // mid-drag.
    svgRef.current?.setPointerCapture(event.pointerId)

    if (tool === 'player' || tool === 'ball') {
      const team = tool === 'ball' ? 'ball' : 'us'
      onSceneChange(addMarker(scene, team, point), true)
      return
    }
    if (tool === 'arrow' || tool === 'zone') {
      setPending({ from: point, to: point })
      return
    }

    const hit = hitTest(scene, point)
    onSelect(hit)
    if (!hit) return
    if (tool === 'delete') {
      onSceneChange(remove(scene, hit), true)
      onSelect(null)
      return
    }
    dragRef.current = { selection: hit, origin: point, moved: false }
  }

  const onPointerMove = (event: React.PointerEvent) => {
    const point = pointAt(event)
    if (pending) {
      setPending({ ...pending, to: point })
      return
    }
    const drag = dragRef.current
    if (!drag) return

    drag.moved = true
    if (drag.selection.kind === 'marker') {
      onSceneChange(moveMarker(scene, drag.selection.id, point), false)
    } else if (drag.selection.kind === 'arrow' && drag.selection.end) {
      onSceneChange(
        moveArrowEnd(scene, drag.selection.id, drag.selection.end, point),
        false,
      )
    } else {
      // A whole zone, or a whole unbound arrow: translated by how far the
      // pointer has come, so the shape keeps its size.
      onSceneChange(
        translate(scene, drag.selection, {
          x: point.x - drag.origin.x,
          y: point.y - drag.origin.y,
        }),
        false,
      )
      drag.origin = point
    }
  }

  const onPointerUp = (event: React.PointerEvent) => {
    const point = pointAt(event)
    if (pending) {
      if (tool === 'zone') {
        onSceneChange(addZone(scene, pending.from, point), true)
      } else {
        // Starting on a token binds the arrow to it.
        const start = hitTest(scene, pending.from)
        const markerId = start?.kind === 'marker' ? start.id : null
        onSceneChange(addArrow(scene, 'movement', pending.from, point, markerId), true)
      }
      setPending(null)
      return
    }
    const drag = dragRef.current
    if (drag) {
      // One history entry per gesture, not per pointer event — and none at all
      // for a click that selected something without moving it.
      if (drag.moved) onSceneChange(scene, true)
      dragRef.current = null
    }
  }

  const isSelected = (kind: Selection['kind'], id: string) =>
    selection?.kind === kind && selection.id === id

  const zoneLabels = zoneLabelPositions(scene.zones)
  const captionLines = wrapCaption(scene.caption ?? '', CAPTION_WIDTH)
  const height =
    PITCH_H +
    2 * MARGIN +
    (captionLines.length ? LABEL_LINE_HEIGHT * captionLines.length + 12 : 0)

  return (
    <svg
      ref={svgRef}
      className={`pitch pitch-editable tool-${tool}`}
      viewBox={`0 0 ${PITCH_W + 2 * MARGIN} ${height}`}
      onPointerDown={onPointerDown}
      onPointerMove={onPointerMove}
      onPointerUp={onPointerUp}
      onPointerCancel={() => {
        dragRef.current = null
        setPending(null)
      }}
      role="application"
      aria-label="Sketch editor"
    >
      <defs>
        {(['movement', 'pass'] as const).map((kind) => (
          <marker
            key={kind}
            id={`edit-head-${kind}`}
            viewBox="0 0 10 10"
            refX="9"
            refY="5"
            markerWidth="6"
            markerHeight="6"
            orient="auto-start-reverse"
          >
            <path d="M 0 0 L 10 5 L 0 10 z" className={`head-${kind}`} />
          </marker>
        ))}
      </defs>

      <PitchMarkings />

      {scene.zones.map((zone, i) => (
        <g key={zone.zone_id}>
          <polygon
            className={isSelected('zone', zone.zone_id) ? 'zone selected' : 'zone'}
            points={zone.polygon.map((p) => px(p).join(',')).join(' ')}
          />
          <text x={zoneLabels[i][0]} y={zoneLabels[i][1]} className="zone-label">
            {zone.label}
          </text>
        </g>
      ))}

      {scene.arrows.map((arrow) => {
        const [x1, y1] = px(arrow.from)
        const [x2, y2] = px(arrow.to)
        return (
          <g key={arrow.arrow_id}>
            <line
              x1={x1}
              y1={y1}
              x2={x2}
              y2={y2}
              className={`arrow arrow-${arrow.kind}${
                isSelected('arrow', arrow.arrow_id) ? ' selected' : ''
              }`}
              markerEnd={`url(#edit-head-${arrow.kind})`}
            />
            {/* The free end gets a handle; a bound start moves with its marker. */}
            {arrow.order != null && (
              <text x={(x1 + x2) / 2} y={(y1 + y2) / 2 - 10} className="order">
                {arrow.order}
              </text>
            )}
            {!arrow.marker_id && (
              <circle className="handle" cx={x1} cy={y1} r={GRAB_RADIUS * PITCH_W} />
            )}
            <circle className="handle" cx={x2} cy={y2} r={GRAB_RADIUS * PITCH_W} />
          </g>
        )
      })}

      {scene.markers.map((marker) => {
        const [cx, cy] = px(marker.at)
        const r = marker.team === 'ball' ? 9 : 16
        return (
          <g
            key={marker.marker_id}
            className={
              isSelected('marker', marker.marker_id) ? 'marker selected' : 'marker'
            }
          >
            <circle cx={cx} cy={cy} r={r} fill={TEAM_COLOUR[marker.team]} />
            {marker.number != null && (
              <text x={cx} y={cy + 6} className="shirt">
                {marker.number}
              </text>
            )}
            {marker.label && (
              <text x={cx} y={cy + r + 18} className="marker-label">
                {marker.label}
              </text>
            )}
          </g>
        )
      })}

      {captionLines.map((line, i) => (
        <text
          key={i}
          x={MARGIN}
          y={PITCH_H + 2 * MARGIN + 4 + i * LABEL_LINE_HEIGHT}
          className="caption"
        >
          {line}
        </text>
      ))}

      {pending && (
        <g className="pending">
          {tool === 'zone' ? (
            <rect
              x={Math.min(px(pending.from)[0], px(pending.to)[0])}
              y={Math.min(px(pending.from)[1], px(pending.to)[1])}
              width={Math.abs(px(pending.to)[0] - px(pending.from)[0])}
              height={Math.abs(px(pending.to)[1] - px(pending.from)[1])}
            />
          ) : (
            <line
              x1={px(pending.from)[0]}
              y1={px(pending.from)[1]}
              x2={px(pending.to)[0]}
              y2={px(pending.to)[1]}
            />
          )}
        </g>
      )}
    </svg>
  )
}
