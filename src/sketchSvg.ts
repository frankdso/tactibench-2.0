// Builds a standalone SVG file from a sketch: same geometry as the plan view, but with the colours
// written in, so it opens the same in a browser, Inkscape, Illustrator or a LaTeX/Word document.

import type { Arrow, PlayerMarker, Point, Zone } from './corpus'
import {
  BOXES,
  CAPTION_WIDTH,
  CENTRE_CIRCLE,
  LABEL_LINE_HEIGHT,
  MARGIN,
  PITCH_H,
  PITCH_W,
  px,
  wrapCaption,
  zoneLabelPositions,
} from './pitchGeometry'

export type SvgTheme = 'dark' | 'print'
export type SvgScene = {
  caption?: string | null
  markers: PlayerMarker[]
  arrows: Arrow[]
  zones: (Omit<Zone, 'polygon'> & { polygon: Point[] })[]
}

const THEMES = {
  dark: {
    ground: '#0d2b1f',
    lines: 'rgba(242,247,244,0.35)',
    us: '#4f9cf0',
    them: '#ff5f56',
    ball: '#f2f7f4',
    outline: '#0a0d0c',
    pass: '#f2f7f4',
    zoneText: '#7fc0ff',
    text: '#e4ede8',
    caption: '#8da096',
  },
  print: {
    ground: '#ffffff',
    lines: '#9aa5a0',
    us: '#1f6fcf',
    them: '#d93a32',
    ball: '#ffffff',
    outline: '#1b1f1d',
    pass: '#1b1f1d',
    zoneText: '#1f6fcf',
    text: '#1b1f1d',
    caption: '#4a5550',
  },
}

const FONT = 'Archivo, Helvetica, Arial, sans-serif'

export function escapeXml(text: string) {
  return text
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
}

const n = (v: number) => String(Math.round(v * 10) / 10)

function markings(c: (typeof THEMES)['dark']) {
  const midX = MARGIN + PITCH_W / 2
  const midY = MARGIN + PITCH_H / 2
  const boxes = BOXES.flatMap(([depth, width]) => [
    `<rect x="${n(MARGIN)}" y="${n(midY - width / 2)}" width="${depth}" height="${width}"/>`,
    `<rect x="${n(MARGIN + PITCH_W - depth)}" y="${n(midY - width / 2)}" width="${depth}" height="${width}"/>`,
  ])
  return [
    `<g fill="none" stroke="${c.lines}" stroke-width="2">`,
    `<rect x="${MARGIN}" y="${MARGIN}" width="${PITCH_W}" height="${PITCH_H}"/>`,
    `<line x1="${n(midX)}" y1="${MARGIN}" x2="${n(midX)}" y2="${MARGIN + PITCH_H}"/>`,
    `<circle cx="${n(midX)}" cy="${n(midY)}" r="${CENTRE_CIRCLE}"/>`,
    ...boxes,
    '</g>',
  ].join('\n')
}

function zone(z: SvgScene['zones'][number], [lx, ly]: [number, number], c: (typeof THEMES)['dark']) {
  const points = z.polygon.map((p) => px(p).map(n).join(',')).join(' ')
  return [
    `<g id="zone-${escapeXml(z.zone_id)}">`,
    `<polygon points="${points}" fill="${c.us}" fill-opacity="0.12" stroke="${c.us}" stroke-dasharray="8 6" stroke-width="2"/>`,
    `<text x="${n(lx)}" y="${n(ly)}" fill="${c.zoneText}" font-size="19" font-weight="600" text-anchor="middle">${escapeXml(z.label)}</text>`,
    '</g>',
  ].join('\n')
}

function arrow(a: Arrow, c: (typeof THEMES)['dark']) {
  const [x1, y1] = px(a.from)
  const [x2, y2] = px(a.to)
  const colour = a.kind === 'pass' ? c.pass : c.us
  const dash = a.kind === 'movement' ? ' stroke-dasharray="6 5"' : ''
  const order =
    a.order != null
      ? `\n<text x="${n((x1 + x2) / 2)}" y="${n((y1 + y2) / 2 - 10)}" fill="${c.text}" font-size="17" font-weight="500" text-anchor="middle">${a.order}</text>`
      : ''
  return (
    `<g id="arrow-${escapeXml(a.arrow_id)}">\n` +
    `<line x1="${n(x1)}" y1="${n(y1)}" x2="${n(x2)}" y2="${n(y2)}" stroke="${colour}" stroke-width="4"${dash} marker-end="url(#head-${a.kind})"/>` +
    `${order}\n</g>`
  )
}

function marker(m: PlayerMarker, c: (typeof THEMES)['dark']) {
  const [cx, cy] = px(m.at)
  const r = m.team === 'ball' ? 9 : 16
  const fill = m.team === 'us' ? c.us : m.team === 'opponent' ? c.them : c.ball
  const label = m.label
    ? `\n<text x="${n(cx)}" y="${n(cy + r + 18)}" fill="${c.text}" font-size="17" font-weight="500" text-anchor="middle">${escapeXml(m.label)}</text>`
    : ''
  return (
    `<g id="marker-${escapeXml(m.marker_id)}">\n` +
    `<circle cx="${n(cx)}" cy="${n(cy)}" r="${r}" fill="${fill}" stroke="${c.outline}" stroke-width="3"/>` +
    `${label}\n</g>`
  )
}

export function sketchToSvg(
  scene: SvgScene,
  { title, id, theme = 'dark' }: { title?: string; id?: string; theme?: SvgTheme } = {},
) {
  const c = THEMES[theme]
  const caption = wrapCaption(scene.caption ?? '', CAPTION_WIDTH)
  const width = PITCH_W + 2 * MARGIN
  const height =
    PITCH_H + 2 * MARGIN + (caption.length ? LABEL_LINE_HEIGHT * caption.length + 12 : 0)
  const labels = zoneLabelPositions(scene.zones)
  const heads = (['movement', 'pass'] as const).map(
    (kind) =>
      `<marker id="head-${kind}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">` +
      `<path d="M 0 0 L 10 5 L 0 10 z" fill="${kind === 'pass' ? c.pass : c.us}"/></marker>`,
  )

  return [
    '<?xml version="1.0" encoding="UTF-8"?>',
    `<svg xmlns="http://www.w3.org/2000/svg" width="${width}" height="${height}" viewBox="0 0 ${width} ${height}" font-family="${FONT}"${id ? ` data-pattern-id="${escapeXml(id)}"` : ''}>`,
    `<title>${escapeXml(title ?? scene.caption ?? 'TactiBench sketch')}</title>`,
    `<desc>TactiBench sketch${id ? ` for ${escapeXml(id)}` : ''}. Attacking left to right on a 105 x 68 m pitch at 10 px per metre.</desc>`,
    `<defs>\n${heads.join('\n')}\n</defs>`,
    `<rect width="${width}" height="${height}" fill="${c.ground}"/>`,
    markings(c),
    ...scene.zones.map((z, i) => zone(z, labels[i], c)),
    ...scene.arrows.map((a) => arrow(a, c)),
    ...scene.markers.map((m) => marker(m, c)),
    ...caption.map(
      (line, i) =>
        `<text x="${MARGIN}" y="${PITCH_H + 2 * MARGIN + 4 + i * LABEL_LINE_HEIGHT}" fill="${c.caption}" font-size="19">${escapeXml(line)}</text>`,
    ),
    '</svg>',
    '',
  ].join('\n')
}

export function downloadSvg(scene: SvgScene, id: string, title: string, theme: SvgTheme) {
  const blob = new Blob([sketchToSvg(scene, { id, title, theme })], { type: 'image/svg+xml' })
  const link = document.createElement('a')
  link.href = URL.createObjectURL(blob)
  link.download = theme === 'print' ? `${id}.print.svg` : `${id}.svg`
  link.click()
  setTimeout(() => URL.revokeObjectURL(link.href), 1000)
}
