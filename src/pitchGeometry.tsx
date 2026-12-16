/**
 * The plan-view pitch, shared by the read-only and editable renderers.
 *
 * Extracted because there were two copies drifting apart: markings, the
 * coordinate map and the team colours were duplicated, and the editor's copy
 * had quietly lost zone labels, arrow order badges and the caption — so an
 * author could set a label in the inspector and never see it on the pitch.
 *
 * This is the one definition of what a sketch looks like from above.
 */

import type { Point } from './corpus'

export const PITCH_W = 1050
export const PITCH_H = 680
export const MARGIN = 30
export const LABEL_LINE_HEIGHT = 26

export const TEAM_COLOUR: Record<string, string> = {
  us: 'var(--us)',
  opponent: 'var(--them)',
  ball: 'var(--ball)',
}

export const px = (p: Point): [number, number] => [
  MARGIN + p.x * PITCH_W,
  MARGIN + p.y * PITCH_H,
]

// Penalty area 16.5 m x 40.3 m, goal area 5.5 m x 18.3 m, at 10 px/m.
export const BOXES: [number, number][] = [
  [165, 403],
  [55, 183],
]
export const CENTRE_CIRCLE = 91.5

export function PitchMarkings() {
  const midX = MARGIN + PITCH_W / 2
  const midY = MARGIN + PITCH_H / 2
  return (
    <g className="markings">
      <rect x={MARGIN} y={MARGIN} width={PITCH_W} height={PITCH_H} />
      <line x1={midX} y1={MARGIN} x2={midX} y2={MARGIN + PITCH_H} />
      <circle cx={midX} cy={midY} r={CENTRE_CIRCLE} />
      {BOXES.map(([depth, width]) => (
        <g key={depth}>
          <rect x={MARGIN} y={midY - width / 2} width={depth} height={width} />
          <rect
            x={MARGIN + PITCH_W - depth}
            y={midY - width / 2}
            width={depth}
            height={width}
          />
        </g>
      ))}
    </g>
  )
}

/**
 * Stacks zone labels that would otherwise overlap.
 *
 * Nested zones — a build-up third inside the opponent half — share a top edge,
 * so their labels land on each other without this.
 */
export function zoneLabelPositions(
  zones: { label: string; polygon: Point[] }[],
): [number, number][] {
  const placed: [number, number, number][] = []
  return zones.map((zone) => {
    const cx = zone.polygon.reduce((s, p) => s + p.x, 0) / zone.polygon.length
    const top = Math.min(...zone.polygon.map((p) => p.y))
    const [x0, ly0] = px({ x: cx, y: top })
    let ly = ly0 + LABEL_LINE_HEIGHT
    const halfWidth = zone.label.length * 5.5
    // keep long labels on the canvas instead of running off the side
    const lx = Math.min(Math.max(x0, halfWidth + 4), PITCH_W + 2 * MARGIN - halfWidth - 4)
    while (
      placed.some(
        ([pxx, pyy, pw]) =>
          Math.abs(ly - pyy) < LABEL_LINE_HEIGHT &&
          Math.abs(lx - pxx) < halfWidth + pw,
      )
    ) {
      ly += LABEL_LINE_HEIGHT
    }
    placed.push([lx, ly, halfWidth])
    return [lx, ly]
  })
}

export function wrapCaption(text: string, width: number): string[] {
  if (!text) return []
  const lines: string[] = []
  let line = ''
  for (const word of text.split(/\s+/)) {
    if (line && (line + ' ' + word).length > width) {
      lines.push(line)
      line = word
    } else {
      line = line ? line + ' ' + word : word
    }
  }
  if (line) lines.push(line)
  return lines
}

export const CAPTION_WIDTH = Math.floor(PITCH_W / 10)
