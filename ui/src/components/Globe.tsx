import { useEffect, useRef } from 'react'
import type { Presence } from '../types'

type Props = {
  state: Presence
  /** Niveau audio réel émis par le pont (micro ou Piper), mis à jour sans rendu React. */
  levelRef?: { current: number }
}

type Point = { x: number; y: number; z: number }
type Facet = {
  points: [Point, Point, Point, Point]
  center: Point
  band: number
  seed: number
}

const RINGS = 12
const SLICES = 30
const TILT = 0.34

function sphere(lat: number, lon: number): Point {
  const ring = Math.cos(lat)
  return { x: ring * Math.cos(lon), y: Math.sin(lat), z: ring * Math.sin(lon) }
}

/** Une mosaïque de losanges : chaque cellule lat/lon est dessinée comme un
 *  diamant (pôle nord, est, pôle sud, ouest) et décalée d'une demi-cellule
 *  sur les rangs impairs. Géométrie calculée une seule fois. */
function buildFacets(): Facet[] {
  const facets: Facet[] = []
  for (let ring = 0; ring < RINGS; ring += 1) {
    const lat0 = -Math.PI / 2 + (ring / RINGS) * Math.PI
    const lat1 = -Math.PI / 2 + ((ring + 1) / RINGS) * Math.PI
    const latMid = (lat0 + lat1) / 2
    const offset = ring % 2 ? 0.5 : 0
    for (let slice = 0; slice < SLICES; slice += 1) {
      const lonMid = ((slice + offset) / SLICES) * Math.PI * 2
      const half = Math.PI / SLICES
      const center = sphere(latMid, lonMid)
      facets.push({
        points: [
          sphere(lat0, lonMid),
          sphere(latMid, lonMid + half),
          sphere(lat1, lonMid),
          sphere(latMid, lonMid - half),
        ],
        center,
        band: ring / (RINGS - 1),
        seed: (slice * 7 + ring * 13) % 17,
      })
    }
  }
  return facets
}

function rotate(point: Point, cosY: number, sinY: number, cosX: number, sinX: number): Point {
  const x = point.x * cosY - point.z * sinY
  const z = point.x * sinY + point.z * cosY
  return { x, y: point.y * cosX - z * sinX, z: point.y * sinX + z * cosX }
}

export function Globe({ state, levelRef }: Props) {
  const canvasRef = useRef<HTMLCanvasElement>(null)
  const angleRef = useRef(0)
  const smoothRef = useRef(0)

  useEffect(() => {
    const canvas = canvasRef.current
    const context = canvas?.getContext('2d', { alpha: true })
    if (!canvas || !context) return

    const reduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches
    const facets = buildFacets()
    const particles = Array.from({ length: 28 }, (_, index) => ({
      x: ((index * 37) % 100) / 100,
      speed: 0.1 + (index % 5) * 0.035,
      phase: index * 0.71,
    }))

    let width = 1
    let height = 1
    const resize = () => {
      const bounds = canvas.getBoundingClientRect()
      const ratio = Math.min(window.devicePixelRatio || 1, 2)
      width = Math.max(1, bounds.width)
      height = Math.max(1, bounds.height)
      canvas.width = Math.round(width * ratio)
      canvas.height = Math.round(height * ratio)
      context.setTransform(ratio, 0, 0, ratio, 0, 0)
    }
    resize()
    const observer = new ResizeObserver(resize)
    observer.observe(canvas)

    const start = performance.now()
    let previous = start
    let frame = 0

    const draw = (now: number) => {
      const time = (now - start) / 1000
      const delta = Math.min(0.05, (now - previous) / 1000)
      previous = now

      // Lissage du niveau réel : les événements arrivent par paquets, le
      // rendu reste fluide sans provoquer de rendu React à chaque échantillon.
      const target = levelRef?.current ?? 0
      smoothRef.current += (target - smoothRef.current) * 0.2
      const level = smoothRef.current

      const speed = state === 'think' ? 0.62 : state === 'speak' ? 0.22 : state === 'error' ? 0.08 : 0.15
      if (!reduced) angleRef.current += delta * speed

      context.clearRect(0, 0, width, height)
      const centerX = width / 2
      const centerY = height / 2 - height * 0.015
      const radius = Math.min(width, height) * 0.35

      const halo = context.createRadialGradient(centerX, centerY, radius * 0.15, centerX, centerY, radius * 1.2)
      const haloStrength = state === 'error' ? 0.08 : state === 'listen' ? 0.16 : 0.12
      halo.addColorStop(0, `rgba(230, 0, 38, ${haloStrength})`)
      halo.addColorStop(0.62, 'rgba(155, 15, 24, 0.045)')
      halo.addColorStop(1, 'rgba(155, 15, 24, 0)')
      context.fillStyle = halo
      context.fillRect(0, 0, width, height)

      const angle = angleRef.current
      const cosY = Math.cos(angle)
      const sinY = Math.sin(angle)
      const wobble = state === 'listen' && !reduced ? Math.sin(time * 1.1) * 0.05 : 0
      const cosX = Math.cos(TILT + wobble)
      const sinX = Math.sin(TILT + wobble)
      const breath = state === 'idle' ? 0.8 + 0.2 * Math.sin(time * Math.PI * 0.4) : 1
      const stutter = state === 'error' ? (Math.sin(time * 17) > 0 ? 1 : 0.3) : 1

      const visible: { facet: Facet; points: Point[]; depth: number }[] = []
      for (const facet of facets) {
        const rotated = facet.points.map((point) => rotate(point, cosY, sinY, cosX, sinX))
        const depth = rotate(facet.center, cosY, sinY, cosX, sinX).z
        if (depth < -0.16) continue
        visible.push({ facet, points: rotated, depth })
      }
      visible.sort((left, right) => left.depth - right.depth)

      for (const { facet, points, depth } of visible) {
        const light = Math.max(0, depth)
        const jitter = state === 'listen' && !reduced ? level * 7 : 0
        let alpha = (0.09 + 0.46 * light) * breath * stutter
        if (state === 'think') alpha += (0.5 + 0.5 * Math.sin(facet.band * 11 - time * 4)) * 0.24 * light
        if (state === 'listen') alpha += 0.1 * light
        if (state === 'error') alpha *= 0.85

        const red = state === 'error' ? 148 + 62 * light : 122 + 108 * light
        const green = state === 'error' ? 36 + 42 * light : 6 + 14 * light
        const blue = state === 'error' ? 12 + 8 * light : 16 + 28 * light

        context.beginPath()
        points.forEach((point, index) => {
          const perspective = 1 + 0.12 * point.z
          const x = centerX + point.x * radius * perspective + jitter * Math.sin(facet.seed + index)
          const y = centerY - point.y * radius * perspective + jitter * Math.cos(facet.seed + index)
          if (index === 0) context.moveTo(x, y)
          else context.lineTo(x, y)
        })
        context.closePath()
        context.fillStyle = `rgba(${Math.round(red)}, ${Math.round(green)}, ${Math.round(blue)}, ${alpha.toFixed(3)})`
        context.fill()
        context.strokeStyle = `rgba(255, 96, 84, ${(0.035 + 0.13 * light).toFixed(3)})`
        context.lineWidth = 0.7
        context.stroke()
      }

      // Écoute : particules montantes, uniquement dans l'hémisphère avant.
      if (state === 'listen' && !reduced) {
        context.fillStyle = 'rgba(255, 92, 78, 0.5)'
        for (const particle of particles) {
          const progress = (time * particle.speed * (0.5 + level * 2.5) + particle.phase * 0.12) % 1
          const x = centerX + (particle.x - 0.5) * radius * 1.5
          const y = centerY + radius * 0.75 - progress * radius * 1.7
          context.globalAlpha = Math.sin(progress * Math.PI) * (0.25 + level * 0.75)
          context.fillRect(x, y, 1.6, 1.6)
        }
        context.globalAlpha = 1
      }

      // Parole : ondes concentriques synchrones avec la synthèse locale.
      if (state === 'speak') {
        for (let ring = 0; ring < 3; ring += 1) {
          const progress = ((time * 0.42 + ring / 3) % 1)
          context.beginPath()
          context.arc(centerX, centerY, radius * (0.5 + progress * 0.85), 0, Math.PI * 2)
          context.strokeStyle = `rgba(255, 78, 62, ${((1 - progress) * (0.12 + level * 0.35)).toFixed(3)})`
          context.lineWidth = 1
          context.stroke()
        }
      }

      // Forme d'onde sous le globe pendant la parole.
      if (state === 'speak') {
        const baseline = centerY + radius * 1.08
        context.strokeStyle = 'rgba(230, 0, 38, 0.72)'
        context.lineWidth = 1.6
        context.beginPath()
        for (let x = 0; x <= 56; x += 1) {
          const position = centerX - radius * 0.8 + (x / 56) * radius * 1.6
          const envelope = Math.sin((x / 56) * Math.PI)
          const amplitude = (Math.sin(time * 9 + x * 0.5) * 0.6 + Math.sin(time * 15 - x * 0.23) * 0.4) * envelope * (0.2 + level * 1.8)
          const y = baseline + amplitude * 13
          if (x === 0) context.moveTo(position, y)
          else context.lineTo(position, y)
        }
        context.stroke()
      }

      frame = requestAnimationFrame(draw)
    }

    frame = requestAnimationFrame(draw)
    return () => {
      cancelAnimationFrame(frame)
      observer.disconnect()
    }
  }, [state])

  return (
    <canvas
      ref={canvasRef}
      className="globe-canvas"
      role="img"
      aria-label={`Globe tactique : état ${state}`}
    />
  )
}
