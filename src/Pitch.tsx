/**
 * Renders a sketch `Scene`.
 *
 * Geometry matches `tools/src/tactibench/svg.py` so what an author sees here is
 * what ships in the release. If you change one, change the other: the test
 * `test_svg.py` and this file are the two renderers of one scene format.
 */

import type { Arrow, LoadedScene, PlayerMarker } from './corpus'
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
} from './pitchGeometry'

function ArrowShape({ arrow }: { arrow: Arrow }) {
  const [x1, y1] = px(arrow.from)
  const [x2, y2] = px(arrow.to)
  return (
    <g>
      <line
        x1={x1}
        y1={y1}
        x2={x2}
        y2={y2}
        className={`arrow arrow-${arrow.kind}`}
        markerEnd={`url(#head-${arrow.kind})`}
      />
      {arrow.order !== null && arrow.order !== undefined && (
        <text x={(x1 + x2) / 2} y={(y1 + y2) / 2 - 10} className="order">
          {arrow.order}
        </text>
      )}
    </g>
  )
}

function Marker({
  marker,
  highlighted,
}: {
  marker: PlayerMarker
  highlighted: boolean
}) {
  const [cx, cy] = px(marker.at)
  const r = marker.team === 'ball' ? 9 : 16
  return (
    <g className={highlighted ? 'marker highlighted' : 'marker'}>
      <circle cx={cx} cy={cy} r={r} fill={TEAM_COLOUR[marker.team]} />
      {marker.label && (
        <text x={cx} y={cy + r + 18} className="marker-label">
          {marker.label}
        </text>
      )}
    </g>
  )
}

export default function Pitch({
  scene,
  highlightParticipant,
}: {
  scene: LoadedScene
  /** Participant role to emphasise, driven by hovering the definition. */
  highlightParticipant?: string | null
}) {
  const labels = zoneLabelPositions(scene.zones)
  const captionLines = wrapCaption(scene.caption ?? '', CAPTION_WIDTH)
  const height =
    PITCH_H +
    2 * MARGIN +
    (captionLines.length ? LABEL_LINE_HEIGHT * captionLines.length + 12 : 0)

  return (
    <svg
      className="pitch"
      viewBox={`0 0 ${PITCH_W + 2 * MARGIN} ${height}`}
      role="img"
      aria-label={scene.caption ?? 'tactical sketch'}
    >
      <defs>
        {(['movement', 'pass'] as const).map((kind) => (
          <marker
            key={kind}
            id={`head-${kind}`}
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
            className="zone"
            points={zone.polygon.map((p) => px(p).join(',')).join(' ')}
          />
          <text x={labels[i][0]} y={labels[i][1]} className="zone-label">
            {zone.label}
          </text>
        </g>
      ))}

      {scene.arrows.map((arrow) => (
        <ArrowShape key={arrow.arrow_id} arrow={arrow} />
      ))}

      {scene.markers.map((marker) => (
        <Marker
          key={marker.marker_id}
          marker={marker}
          highlighted={
            !!highlightParticipant && marker.participant === highlightParticipant
          }
        />
      ))}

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
    </svg>
  )
}

