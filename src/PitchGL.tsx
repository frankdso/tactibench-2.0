/**
 * Perspective view of a sketch scene.
 *
 * This is a presentation view, not the authoritative one. The release ships the
 * flat plan rendered by `tools/src/tactibench/svg.py`, and verification work is
 * done on 2-D animations, because spatial judgement is easier from directly
 * above. What perspective buys is honesty about one thing the flat view gets
 * wrong: a pass is a ball travelling through the air, so it is drawn as an arc
 * rather than a line on the ground.
 */

import { useEffect, useRef } from 'react'
import * as THREE from 'three'
import type { Arrow, LoadedScene, PlayerMarker, Zone } from './corpus'
import { createPitchTexture, PITCH_LENGTH, PITCH_WIDTH } from './pitchTexture'
import { buildStadium } from './stadium'

const TEAM_COLOUR: Record<string, number> = {
  us: 0x4f9cf0,
  opponent: 0xff5f56,
  ball: 0xf2f7f4,
}

/** Normalised sketch space (0..1) to pitch metres, centred on the halfway line. */
const toWorld = (p: { x: number; y: number }) =>
  new THREE.Vector3(
    (p.x - 0.5) * PITCH_LENGTH,
    0,
    (p.y - 0.5) * PITCH_WIDTH,
  )

function buildZone(zone: Zone): THREE.Object3D {
  const shape = new THREE.Shape()
  zone.polygon.forEach((point, i) => {
    const v = toWorld(point)
    if (i === 0) shape.moveTo(v.x, v.z)
    else shape.lineTo(v.x, v.z)
  })
  shape.closePath()

  const group = new THREE.Group()

  const fill = new THREE.Mesh(
    new THREE.ShapeGeometry(shape),
    new THREE.MeshBasicMaterial({
      color: 0x4f9cf0,
      transparent: true,
      opacity: 0.19,
      depthWrite: false,
      side: THREE.DoubleSide,
      polygonOffset: true,
      polygonOffsetFactor: -2,
      polygonOffsetUnits: -2,
    }),
  )
  fill.rotation.x = Math.PI / 2
  fill.position.y = 0.04
  group.add(fill)

  const outline = new THREE.LineLoop(
    new THREE.BufferGeometry().setFromPoints(
      zone.polygon.map((p) => {
        const v = toWorld(p)
        return new THREE.Vector3(v.x, 0.06, v.z)
      }),
    ),
    new THREE.LineBasicMaterial({ color: 0x9ed0ff, transparent: true, opacity: 0.95 }),
  )
  group.add(outline)
  return group
}

/** The shirt number, drawn flat on top of the token. */
function numberTexture(value: number): THREE.CanvasTexture {
  const canvas = document.createElement('canvas')
  canvas.width = 128
  canvas.height = 128
  const ctx = canvas.getContext('2d')!
  ctx.clearRect(0, 0, 128, 128)
  ctx.fillStyle = '#ffffff'
  ctx.font = '700 72px Archivo, system-ui, sans-serif'
  ctx.textAlign = 'center'
  ctx.textBaseline = 'middle'
  ctx.fillText(String(value), 64, 70)
  const texture = new THREE.CanvasTexture(canvas)
  texture.colorSpace = THREE.SRGBColorSpace
  return texture
}


function buildMarker(marker: PlayerMarker): THREE.Object3D {
  const at = toWorld(marker.at)
  const colour = TEAM_COLOUR[marker.team] ?? 0xffffff
  const group = new THREE.Group()
  group.position.set(at.x, 0, at.z)

  if (marker.team === 'ball') {
    const ball = new THREE.Mesh(
      new THREE.SphereGeometry(0.6, 24, 16),
      new THREE.MeshStandardMaterial({ color: colour, roughness: 0.45 }),
    )
    ball.position.y = 0.6
    ball.castShadow = true
    group.add(ball)
    return group
  }

  // A low disc rather than a figure: the sketch vocabulary is deliberately
  // constrained, and a token says "a player is here" without implying a pose.
  const disc = new THREE.Mesh(
    new THREE.CylinderGeometry(1.95, 1.95, 0.6, 40),
    new THREE.MeshStandardMaterial({
      color: colour,
      roughness: 0.38,
      metalness: 0.05,
      emissive: colour,
      emissiveIntensity: 0.18,
    }),
  )
  disc.position.y = 0.28
  disc.castShadow = true
  group.add(disc)

  // A soft ring on the turf, so a token reads as standing on the pitch rather
  // than floating above it.
  const ring = new THREE.Mesh(
    new THREE.RingGeometry(2.1, 2.75, 40),
    new THREE.MeshBasicMaterial({
      color: colour,
      transparent: true,
      opacity: 0.22,
      side: THREE.DoubleSide,
      depthWrite: false,
    }),
  )
  ring.rotation.x = -Math.PI / 2
  ring.position.y = 0.05
  group.add(ring)

  if (marker.number != null) {
    const shirt = new THREE.Mesh(
      new THREE.CircleGeometry(1.55, 32),
      new THREE.MeshBasicMaterial({
        map: numberTexture(marker.number),
        transparent: true,
        depthWrite: false,
      }),
    )
    // Laid flat, the texture's up axis already points away from the default
    // camera, which is upright on screen. Rotating it was what turned the
    // numbers over.
    shirt.rotation.x = -Math.PI / 2
    shirt.position.y = 0.59
    group.add(shirt)
  }

  return group
}

function buildArrow(arrow: Arrow): THREE.Object3D {
  const from = toWorld(arrow.from)
  const to = toWorld(arrow.to)
  const group = new THREE.Group()
  const isPass = arrow.kind === 'pass'
  const colour = isPass ? 0xf2f7f4 : 0x4f9cf0

  const distance = from.distanceTo(to)
  // A pass leaves the ground; a run does not.
  const lift = isPass ? Math.min(7, distance * 0.3) : 0
  const mid = from
    .clone()
    .add(to)
    .multiplyScalar(0.5)
    .setY(lift + (isPass ? 0.6 : 0.12))

  const curve = new THREE.QuadraticBezierCurve3(
    from.clone().setY(isPass ? 0.6 : 0.12),
    mid,
    to.clone().setY(isPass ? 0.9 : 0.12),
  )

  const material = new THREE.MeshStandardMaterial({
    color: colour,
    roughness: 0.5,
    emissive: colour,
    emissiveIntensity: isPass ? 0.3 : 0.2,
  })

  if (isPass) {
    const tube = new THREE.Mesh(
      new THREE.TubeGeometry(curve, 56, 0.28, 12, false),
      material,
    )
    tube.castShadow = true
    group.add(tube)
  } else {
    // A run is dashed on the turf, matching the flat plan's vocabulary.
    const dashes = Math.max(3, Math.round(distance / 2.4))
    for (let i = 0; i < dashes; i += 1) {
      const a = curve.getPoint(i / dashes)
      const b = curve.getPoint((i + 0.55) / dashes)
      const segment = new THREE.Mesh(
        new THREE.TubeGeometry(
          new THREE.LineCurve3(a, b),
          1,
          0.24,
          8,
          false,
        ),
        material,
      )
      group.add(segment)
    }
  }

  // Head, aimed along the curve's final tangent.
  const head = new THREE.Mesh(
    new THREE.ConeGeometry(0.95, 2.8, 20),
    material,
  )
  const end = curve.getPoint(1)
  const tangent = curve.getTangent(1).normalize()
  head.position.copy(end)
  head.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), tangent)
  head.castShadow = true
  group.add(head)

  return group
}

export default function PitchGL({ scene: sketch }: { scene: LoadedScene }) {
  const hostRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    const host = hostRef.current
    if (!host) return

    const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true })
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2))
    renderer.shadowMap.enabled = true
    renderer.shadowMap.type = THREE.PCFShadowMap
    host.appendChild(renderer.domElement)
    renderer.domElement.style.display = 'block'
    renderer.domElement.style.width = '100%'
    renderer.domElement.style.height = '100%'

    const scene = new THREE.Scene()
    // Fog distances are set from the fitted camera distance in fitDistance().
    // Fixed values cannot work: the fit distance depends on the viewport's
    // aspect, and on a narrow pane it more than doubles, which previously sank
    // the whole pitch into the fog and rendered it near-black.
    const fog = new THREE.Fog(0x090c0b, 200, 420)
    scene.fog = fog

    const camera = new THREE.PerspectiveCamera(34, 1, 5, 500)

    // Turf.
    const texture = new THREE.CanvasTexture(createPitchTexture())
    texture.colorSpace = THREE.SRGBColorSpace
    texture.anisotropy = renderer.capabilities.getMaxAnisotropy()
    const turf = new THREE.Mesh(
      new THREE.PlaneGeometry(PITCH_LENGTH, PITCH_WIDTH),
      new THREE.MeshStandardMaterial({ map: texture, roughness: 0.95 }),
    )
    turf.rotation.x = -Math.PI / 2
    turf.receiveShadow = true
    scene.add(turf)

    // A darker apron so the pitch sits in a stadium rather than on a void.
    const apron = new THREE.Mesh(
      new THREE.PlaneGeometry(PITCH_LENGTH * 9, PITCH_WIDTH * 12),
      new THREE.MeshStandardMaterial({ color: 0x0a0f0d, roughness: 1 }),
    )
    apron.rotation.x = -Math.PI / 2
    apron.position.y = -1.2
    apron.receiveShadow = true
    scene.add(apron)

    const stadium = buildStadium()
    stadium.group.traverse((object) => {
      const mesh = object as THREE.Mesh
      if (mesh.isMesh) mesh.receiveShadow = true
    })
    scene.add(stadium.group)

    scene.add(new THREE.AmbientLight(0xc8e0d6, 2.1))
    // Sky/ground fill, so the turf is not lit from two points alone.
    scene.add(new THREE.HemisphereLight(0xbcd8ff, 0x0d1f18, 1.1))

    // Two floodlights from opposite corners, the way a ground is actually lit.
    for (const [x, z, intensity] of [
      [-70, -60, 2.9],
      [80, 55, 1.9],
    ]) {
      const light = new THREE.DirectionalLight(0xffffff, intensity)
      light.position.set(x, 90, z)
      light.castShadow = true
      light.shadow.mapSize.set(2048, 2048)
      light.shadow.camera.near = 20
      light.shadow.camera.far = 260
      const extent = 80
      light.shadow.camera.left = -extent
      light.shadow.camera.right = extent
      light.shadow.camera.top = extent
      light.shadow.camera.bottom = -extent
      light.shadow.bias = -0.0005
      light.shadow.normalBias = 0.08
      scene.add(light)
    }

    const content = new THREE.Group()
    sketch.zones.forEach((zone) => content.add(buildZone(zone)))
    sketch.arrows.forEach((arrow) => content.add(buildArrow(arrow)))
    sketch.markers.forEach((marker) => content.add(buildMarker(marker)))
    scene.add(content)

    // Label anchors. Zones are labelled at their centre; markers float their
    // label just above the token.
    // offset is in screen pixels, not world units: a token's label has to clear
    // the token itself, and a world-space height barely moves on screen when
    // the camera is looking steeply down.
    const labels: {
      text: string
      at: THREE.Vector3
      zone: boolean
      offset: number
    }[] = []
    for (const zone of sketch.zones) {
      const centre = zone.polygon
        .reduce<THREE.Vector3>(
          (sum, point) => sum.add(toWorld(point)),
          new THREE.Vector3(),
        )
        .divideScalar(zone.polygon.length)
      labels.push({ text: zone.label, at: centre.setY(0.5), zone: true, offset: 0 })
    }
    for (const marker of sketch.markers) {
      if (!marker.label) continue
      const at = toWorld(marker.at)
      labels.push({
        text: marker.label,
        at: at.setY(0.6),
        zone: false,
        offset: -26,
      })
    }

    const labelLayer = document.createElement('div')
    labelLayer.className = 'gl-labels'
    host.appendChild(labelLayer)
    const labelNodes = labels.map((label) => {
      const node = document.createElement('span')
      node.className = label.zone ? 'gl-label gl-label-zone' : 'gl-label'
      node.textContent = label.text
      labelLayer.appendChild(node)
      return node
    })

    // Frame the action, not the pitch. Distance is computed from the content's
    // bounding sphere and the camera frustum rather than guessed, so a sketch
    // in one corner and one spanning half the pitch are both fully in shot.
    const extent = [
      ...sketch.markers.map((m) => toWorld(m.at)),
      ...sketch.zones.flatMap((z) => z.polygon.map(toWorld)),
      ...sketch.arrows.flatMap((a) => [toWorld(a.from), toWorld(a.to)]),
    ]
    const box = new THREE.Box3().setFromPoints(
      extent.length ? extent : [new THREE.Vector3()],
    )
    const look = box.getCenter(new THREE.Vector3())
    look.y = 0
    const radius = Math.max(
      box.getBoundingSphere(new THREE.Sphere()).radius,
      14,
    )

    // Zoom multiplies the fitted distance, so the fit stays the reference
    // point and zoom survives a resize.
    let zoom = 1
    let fitted = 80
    let distance = 80
    const applyZoom = () => {
      distance = fitted * zoom
      fog.near = distance * 1.05
      fog.far = distance * 2.6
    }
    const fitDistance = () => {
      const vertical = THREE.MathUtils.degToRad(camera.fov) / 2
      const horizontal = Math.atan(Math.tan(vertical) * camera.aspect)
      // Whichever axis is tighter decides, plus headroom for the arc's rise.
      fitted = (radius * 1.2) / Math.sin(Math.min(vertical, horizontal))
      applyZoom()
    }

    let frame = 0
    const reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches

    // Pointer drag orbits; otherwise the camera drifts just enough to read as
    // three-dimensional without becoming a screensaver.
    let azimuth = -0.3
    let polar = 0.72
    let dragging = false
    let last = { x: 0, y: 0 }

    const onDown = (e: PointerEvent) => {
      dragging = true
      last = { x: e.clientX, y: e.clientY }
      renderer.domElement.setPointerCapture(e.pointerId)
    }
    const onMove = (e: PointerEvent) => {
      if (!dragging) return
      azimuth -= (e.clientX - last.x) * 0.005
      polar = THREE.MathUtils.clamp(polar - (e.clientY - last.y) * 0.005, 0.25, 1.35)
      last = { x: e.clientX, y: e.clientY }
    }
    const onUp = (e: PointerEvent) => {
      dragging = false
      renderer.domElement.releasePointerCapture(e.pointerId)
    }
    const onWheel = (e: WheelEvent) => {
      // Not passive: the page must not scroll while zooming the pitch.
      e.preventDefault()
      zoom = THREE.MathUtils.clamp(zoom * Math.exp(e.deltaY * 0.0012), 0.38, 2.4)
      applyZoom()
    }
    renderer.domElement.addEventListener('wheel', onWheel, { passive: false })
    renderer.domElement.addEventListener('pointerdown', onDown)
    renderer.domElement.addEventListener('pointermove', onMove)
    renderer.domElement.addEventListener('pointerup', onUp)
    renderer.domElement.addEventListener('pointercancel', onUp)

    const resize = () => {
      const { clientWidth, clientHeight } = host
      if (!clientWidth || !clientHeight) return
      renderer.setSize(clientWidth, clientHeight, false)
      camera.aspect = clientWidth / clientHeight
      camera.updateProjectionMatrix()
      fitDistance()
    }
    const observer = new ResizeObserver(resize)
    observer.observe(host)
    resize()

    let raf = 0
    const tick = () => {
      frame += 1
      const drift = dragging || reduceMotion ? 0 : Math.sin(frame * 0.0022) * 0.06
      const a = azimuth + drift
      camera.position.set(
        look.x + distance * Math.sin(polar) * Math.sin(a),
        distance * Math.cos(polar) + 11,
        look.z + distance * Math.sin(polar) * Math.cos(a),
      )
      camera.lookAt(look)
      renderer.render(scene, camera)

      const { clientWidth: w, clientHeight: h } = host

      // Project first, then resolve overlaps in screen space. A zone's centre
      // and a marker above it frequently land on the same pixels, and which
      // ones collide depends on the camera, so it cannot be solved in 3D.
      const projected = labels.map((label) => {
        const point = label.at.clone().project(camera)
        return {
          behind: point.z > 1,
          x: (point.x * 0.5 + 0.5) * w,
          y: (-point.y * 0.5 + 0.5) * h + label.offset,
          halfWidth: label.text.length * 3.6 + 8,
        }
      })

      const placed: typeof projected = []
      projected.forEach((item) => {
        if (item.behind) return
        let guard = 0
        while (
          guard < 12 &&
          placed.some(
            (other) =>
              Math.abs(item.y - other.y) < 17 &&
              Math.abs(item.x - other.x) < item.halfWidth + other.halfWidth,
          )
        ) {
          item.y += 17
          guard += 1
        }
        placed.push(item)
      })

      projected.forEach((item, i) => {
        const node = labelNodes[i]
        if (item.behind) {
          node.style.opacity = '0'
          return
        }
        node.style.opacity = '1'
        node.style.transform = `translate(-50%, -50%) translate(${item.x}px, ${item.y}px)`
      })

      raf = requestAnimationFrame(tick)
    }
    tick()

    return () => {
      cancelAnimationFrame(raf)
      observer.disconnect()
      renderer.domElement.removeEventListener('wheel', onWheel)
      renderer.domElement.removeEventListener('pointerdown', onDown)
      renderer.domElement.removeEventListener('pointermove', onMove)
      renderer.domElement.removeEventListener('pointerup', onUp)
      renderer.domElement.removeEventListener('pointercancel', onUp)
      scene.traverse((object) => {
        const mesh = object as THREE.Mesh
        mesh.geometry?.dispose()
        const material = mesh.material
        if (Array.isArray(material)) material.forEach((m) => m.dispose())
        else material?.dispose()
      })
      texture.dispose()
      stadium.dispose()
      renderer.dispose()
      host.removeChild(renderer.domElement)
      host.removeChild(labelLayer)
    }
  }, [sketch])

  return <div className="pitch-gl" ref={hostRef} />
}
