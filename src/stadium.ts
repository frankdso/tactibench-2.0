/**
 * The bowl around the pitch.
 *
 * Its job is to fill the empty frame around a sketch and give the turf
 * somewhere to sit, so it stays deliberately dark and low-contrast: the moment
 * the stands compete with the pitch for attention they are wrong.
 *
 * Built as a lofted ring rather than four separate stands, so the corners close
 * properly and the whole bowl is two draw calls.
 */

import * as THREE from 'three'
import { PITCH_LENGTH, PITCH_WIDTH } from './pitchTexture'

/** Points around a rounded rectangle, in the XZ plane. */
function ringPath(halfX: number, halfZ: number, radius: number, perSide: number) {
  const points: THREE.Vector2[] = []
  const corners: [number, number, number][] = [
    [halfX - radius, halfZ - radius, 0],
    [-(halfX - radius), halfZ - radius, Math.PI / 2],
    [-(halfX - radius), -(halfZ - radius), Math.PI],
    [halfX - radius, -(halfZ - radius), -Math.PI / 2],
  ]
  for (const [cx, cz, start] of corners) {
    for (let i = 0; i <= perSide; i += 1) {
      const angle = start + (i / perSide) * (Math.PI / 2)
      points.push(
        new THREE.Vector2(cx + Math.cos(angle) * radius, cz + Math.sin(angle) * radius),
      )
    }
  }
  return points
}

/** Outward normal at each point, from the local tangent. */
function normals(points: THREE.Vector2[]) {
  return points.map((point, i) => {
    const prev = points[(i - 1 + points.length) % points.length]
    const next = points[(i + 1) % points.length]
    const tangent = new THREE.Vector2(next.x - prev.x, next.y - prev.y).normalize()
    const normal = new THREE.Vector2(tangent.y, -tangent.x)
    // Point away from the centre.
    return normal.dot(point) < 0 ? normal.negate() : normal
  })
}

/** A raked tier lofted from an inner edge outward and upward. */
function tier(
  inset: number,
  depth: number,
  bottom: number,
  top: number,
  material: THREE.Material,
) {
  const inner = ringPath(
    PITCH_LENGTH / 2 + inset,
    PITCH_WIDTH / 2 + inset,
    18,
    14,
  )
  const normal = normals(inner)

  const position: number[] = []
  const uv: number[] = []
  const index: number[] = []

  inner.forEach((point, i) => {
    const n = normal[i]
    position.push(point.x, bottom, point.y)
    position.push(point.x + n.x * depth, top, point.y + n.y * depth)
    // Repeat the seat pattern around the bowl rather than stretching it.
    const u = (i / inner.length) * 46
    uv.push(u, 0, u, 1)
  })

  for (let i = 0; i < inner.length; i += 1) {
    const a = i * 2
    const b = ((i + 1) % inner.length) * 2
    index.push(a, b, a + 1, b, b + 1, a + 1)
  }

  const geometry = new THREE.BufferGeometry()
  geometry.setAttribute('position', new THREE.Float32BufferAttribute(position, 3))
  geometry.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2))
  geometry.setIndex(index)
  geometry.computeVertexNormals()
  return new THREE.Mesh(geometry, material)
}

/** Speckled seating. Rows of dots, not a photograph. */
function seatTexture(): THREE.CanvasTexture {
  const canvas = document.createElement('canvas')
  canvas.width = 128
  canvas.height = 128
  const ctx = canvas.getContext('2d')!
  ctx.fillStyle = '#121a20'
  ctx.fillRect(0, 0, 128, 128)
  for (let row = 0; row < 16; row += 1) {
    for (let col = 0; col < 16; col += 1) {
      // A few empty seats and a little tonal variation keep it from reading
      // as a regular grid.
      if (Math.random() < 0.12) continue
      const shade = 26 + Math.random() * 22
      ctx.fillStyle = `rgb(${shade * 0.7}, ${shade}, ${shade * 1.25})`
      ctx.fillRect(col * 8 + 1.5, row * 8 + 1.5, 5, 4)
    }
  }
  const texture = new THREE.CanvasTexture(canvas)
  texture.colorSpace = THREE.SRGBColorSpace
  texture.wrapS = THREE.RepeatWrapping
  texture.wrapT = THREE.ClampToEdgeWrapping
  return texture
}

export function buildStadium(): { group: THREE.Group; dispose: () => void } {
  const group = new THREE.Group()
  const texture = seatTexture()

  const seats = new THREE.MeshStandardMaterial({
    map: texture,
    roughness: 0.95,
    side: THREE.DoubleSide,
  })
  const structure = new THREE.MeshStandardMaterial({
    color: 0x0c1114,
    roughness: 1,
    side: THREE.DoubleSide,
  })

  // Low wall from pitch level up to the first row, so the seating does not
  // appear to grow straight out of the grass.
  group.add(tier(5, 0.5, 0, 2.6, structure))
  group.add(tier(5.5, 26, 2.6, 15, seats))
  group.add(tier(31.5, 22, 17.5, 27, seats))
  // Roof: a dark lip that caps the bowl and hides its open back.
  group.add(tier(53.5, 14, 27.5, 29.5, structure))

  // Floodlight pylons. They explain where the light is coming from.
  const pylon = new THREE.MeshStandardMaterial({ color: 0x11181c, roughness: 1 })
  const lamp = new THREE.MeshBasicMaterial({ color: 0xdceaff })
  for (const [sx, sz] of [
    [1, 1],
    [1, -1],
    [-1, 1],
    [-1, -1],
  ]) {
    const x = sx * (PITCH_LENGTH / 2 + 46)
    const z = sz * (PITCH_WIDTH / 2 + 34)
    const mast = new THREE.Mesh(new THREE.BoxGeometry(1.6, 52, 1.6), pylon)
    mast.position.set(x, 26, z)
    group.add(mast)

    const rig = new THREE.Mesh(new THREE.BoxGeometry(11, 5, 1.4), lamp)
    rig.position.set(x, 53, z)
    rig.lookAt(0, 0, 0)
    group.add(rig)
  }

  return {
    group,
    dispose: () => {
      group.traverse((object) => {
        const mesh = object as THREE.Mesh
        mesh.geometry?.dispose()
      })
      seats.dispose()
      structure.dispose()
      pylon.dispose()
      lamp.dispose()
      texture.dispose()
    },
  }
}
