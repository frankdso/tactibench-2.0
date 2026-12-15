/**
 * Draws the turf and its markings to a canvas, used as the 3D pitch texture.
 *
 * Markings are painted into the texture rather than built as geometry: a
 * penalty arc is four lines and two curves, and at this camera distance a
 * high-resolution texture reads crisper than thin extruded strips would.
 *
 * All measurements are in metres on a 105 x 68 pitch, so the numbers here are
 * the real ones and can be checked against the laws of the game.
 */

export const PITCH_LENGTH = 105
export const PITCH_WIDTH = 68

const PX_PER_M = 20
const LINE_M = 0.12

export function createPitchTexture(): HTMLCanvasElement {
  const canvas = document.createElement('canvas')
  canvas.width = PITCH_LENGTH * PX_PER_M
  canvas.height = PITCH_WIDTH * PX_PER_M
  const ctx = canvas.getContext('2d')!

  const x = (m: number) => (m + PITCH_LENGTH / 2) * PX_PER_M
  const y = (m: number) => (m + PITCH_WIDTH / 2) * PX_PER_M

  // Mowing stripes. Eight bands, the pattern a groundsman actually cuts.
  const bandWidth = canvas.width / 8
  for (let i = 0; i < 8; i += 1) {
    ctx.fillStyle = i % 2 === 0 ? '#16452f' : '#1b5138'
    ctx.fillRect(i * bandWidth, 0, bandWidth + 1, canvas.height)
  }

  // Subtle wear toward the centre circle, so the surface is not perfectly flat.
  const wear = ctx.createRadialGradient(
    canvas.width / 2,
    canvas.height / 2,
    0,
    canvas.width / 2,
    canvas.height / 2,
    canvas.width * 0.45,
  )
  wear.addColorStop(0, 'rgba(255,255,255,0.07)')
  wear.addColorStop(1, 'rgba(255,255,255,0)')
  ctx.fillStyle = wear
  ctx.fillRect(0, 0, canvas.width, canvas.height)

  ctx.strokeStyle = 'rgba(242,247,244,0.9)'
  ctx.lineWidth = LINE_M * PX_PER_M
  ctx.lineCap = 'butt'

  const halfL = PITCH_LENGTH / 2
  const halfW = PITCH_WIDTH / 2

  // Boundary and halfway line.
  ctx.strokeRect(x(-halfL), y(-halfW), PITCH_LENGTH * PX_PER_M, PITCH_WIDTH * PX_PER_M)
  ctx.beginPath()
  ctx.moveTo(x(0), y(-halfW))
  ctx.lineTo(x(0), y(halfW))
  ctx.stroke()

  // Centre circle and spot.
  ctx.beginPath()
  ctx.arc(x(0), y(0), 9.15 * PX_PER_M, 0, Math.PI * 2)
  ctx.stroke()
  ctx.fillStyle = 'rgba(242,247,244,0.9)'
  ctx.beginPath()
  ctx.arc(x(0), y(0), 0.22 * PX_PER_M, 0, Math.PI * 2)
  ctx.fill()

  for (const side of [-1, 1]) {
    const goalLine = side * halfL

    // Penalty area 16.5 x 40.32, goal area 5.5 x 18.32.
    for (const [depth, width] of [
      [16.5, 40.32],
      [5.5, 18.32],
    ]) {
      ctx.strokeRect(
        x(Math.min(goalLine, goalLine - side * depth)),
        y(-width / 2),
        depth * PX_PER_M,
        width * PX_PER_M,
      )
    }

    // Penalty spot at 11 m.
    const spot = goalLine - side * 11
    ctx.beginPath()
    ctx.arc(x(spot), y(0), 0.22 * PX_PER_M, 0, Math.PI * 2)
    ctx.fill()

    // Penalty arc: the part of the 9.15 m circle outside the box.
    const boxEdge = goalLine - side * 16.5
    const dx = Math.abs(boxEdge - spot)
    const theta = Math.acos(dx / 9.15)
    ctx.beginPath()
    if (side === 1) {
      ctx.arc(x(spot), y(0), 9.15 * PX_PER_M, Math.PI - theta, Math.PI + theta)
    } else {
      ctx.arc(x(spot), y(0), 9.15 * PX_PER_M, -theta, theta)
    }
    ctx.stroke()

    // Corner arcs, 1 m.
    for (const corner of [-1, 1]) {
      ctx.beginPath()
      ctx.arc(
        x(goalLine),
        y(corner * halfW),
        1 * PX_PER_M,
        0,
        Math.PI * 2,
      )
      ctx.stroke()
    }
  }

  return canvas
}
