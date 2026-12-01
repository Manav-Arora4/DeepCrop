import React, { useEffect, useMemo, useRef, useState } from 'react'
import * as THREE from 'three'
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js'
import { STLLoader } from 'three/examples/jsm/loaders/STLLoader.js'
import { useQuery } from '@tanstack/react-query'
import clsx from 'clsx'
import { getLatestSensorReading } from '../api/sensors'
import type { SensorReading } from '../api/types'
import PageHeader from '../components/PageHeader'
import { useFeedSource } from '../components/FeedMode'
import { CROP_ID, PLANT_ID } from '../components/Layout'

// Bench-wiring model from cad/wiring_bench.py (mm, Z up), packed by
// `python cad/pack_viewer.py --set wiring --frontend`. Each part names the hover item it belongs to.
const MODEL_URL = '/hardware/models.json'

type Kind = '3v3' | '5v' | 'gnd' | 'signal' | 'none'
type Live = 'air' | 'moisture' | 'ph'

interface Part {
  name: string
  color: string
  group: string
  item: string
  title: string
  info: string
  kind: Kind
  from?: string
  to?: string
  live?: Live
  stl_base64?: string
}

const KIND: Record<Kind, { label: string; className: string } | null> = {
  '3v3': { label: '+3.3 V', className: 'bg-[#FDE3E1] text-[#A3271C]' },
  '5v': { label: '+5 V', className: 'bg-[#FFE8D2] text-[#A24C00]' },
  gnd: { label: 'Ground · 0 V', className: 'bg-[#E4E7E3] text-ink' },
  signal: { label: 'Signal', className: 'bg-[#DDE9FB] text-[#1D4E9E]' },
  none: null,
}

const LEGEND: Array<{ color: string; label: string }> = [
  { color: '#D32F2F', label: '3.3 V' },
  { color: '#F57C00', label: '5 V' },
  { color: '#151515', label: 'Ground' },
  { color: '#2E9E4F', label: 'DHT22 data' },
  { color: '#F2C318', label: 'Moisture signal' },
  { color: '#1E63D6', label: 'pH signal' },
]

const HOME = { pos: new THREE.Vector3(130, 290, 330), target: new THREE.Vector3(40, 0, 5) }
const TOP = { pos: new THREE.Vector3(45, 470, 0.01), target: new THREE.Vector3(45, 0, 0) }
const ESP = { pos: new THREE.Vector3(30, 120, 170), target: new THREE.Vector3(-30, 10, 55) }

const isWire = (p: Part) =>
  p.group === 'Wires' || (p.item.startsWith('crowtail_') && p.item !== 'crowtail_plug') || p.item === 'fork_lead'

function decode(b64: string) {
  const bin = atob(b64)
  const bytes = new Uint8Array(bin.length)
  for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i)
  return bytes.buffer
}

function liveText(live: Live | undefined, r?: SensorReading): string | null {
  if (!live || !r) return null
  const f = (v: number | null, d: number) => (v == null ? '—' : v.toFixed(d))
  if (live === 'air') return `${f(r.temperature, 1)} °C · ${f(r.humidity, 0)} % humidity`
  if (live === 'moisture') return `${f(r.moisture, 1)} % soil moisture`
  return `pH ${f(r.ph, 2)} (relative)`
}

export default function HardwarePage() {
  const source = useFeedSource()
  const { data: reading } = useQuery({
    queryKey: ['sensor-latest', PLANT_ID, CROP_ID, source],
    queryFn: () => getLatestSensorReading(PLANT_ID, CROP_ID, source),
    retry: false,
    refetchInterval: 3_000,
  })

  const mountRef = useRef<HTMLDivElement>(null)
  const api = useRef<{ fly: (v: typeof HOME) => void; setWiresOnly: (on: boolean) => void; setBoard: (on: boolean) => void } | null>(null)
  const [state, setState] = useState<'loading' | 'ready' | 'missing'>('loading')
  const [hover, setHover] = useState<{ part: Part; x: number; y: number } | null>(null)
  const [wiresOnly, setWiresOnly] = useState(false)
  const [board, setBoard] = useState(true)

  useEffect(() => {
    const mount = mountRef.current
    if (!mount) return
    const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true })
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2))
    renderer.outputColorSpace = THREE.SRGBColorSpace
    mount.appendChild(renderer.domElement)

    const scene = new THREE.Scene()
    const camera = new THREE.PerspectiveCamera(32, 1, 2, 4000)
    const controls = new OrbitControls(camera, renderer.domElement)
    controls.enableDamping = true
    controls.minDistance = 40
    controls.maxDistance = 900
    const fly = (v: typeof HOME) => {
      camera.position.copy(v.pos)
      controls.target.copy(v.target)
      controls.update()
    }
    fly(HOME)

    scene.add(new THREE.HemisphereLight(0xffffff, 0xb9c2b4, 1.1))
    const sun = new THREE.DirectionalLight(0xffffff, 1.15)
    sun.position.set(300, 600, 400)
    scene.add(sun)
    const rim = new THREE.DirectionalLight(0xe6f7ea, 0.45)
    rim.position.set(-400, 250, -300)
    scene.add(rim)

    // Desk: a faint 25 mm grid
    const grid = new THREE.GridHelper(600, 24, 0xd5dbd2, 0xe3e8e0)
    grid.position.set(45, -0.3, 0)
    scene.add(grid)

    const model = new THREE.Group()
    model.rotation.x = -Math.PI / 2 // CAD is Z-up
    scene.add(model)

    const meshes: THREE.Mesh[] = []
    const byItem: Record<string, THREE.Mesh[]> = {}
    let hovered: string | null = null
    const paint = () => {
      for (const m of meshes) {
        const p = m.userData.part as Part
        // Neutral brightening: a tinted glow would make a hovered black wire look like the green data wire
        ;(m.material as THREE.MeshStandardMaterial).emissive.setHex(p.item === hovered ? 0x4a4a4a : 0x000000)
      }
    }
    const applyVisibility = (wires: boolean, showBoard: boolean) => {
      for (const m of meshes) {
        const p = m.userData.part as Part
        const mat = m.material as THREE.MeshStandardMaterial
        const faded = wires && !isWire(p)
        mat.opacity = faded ? 0.12 : 1
        mat.transparent = faded
        mat.depthWrite = !faded
        m.visible = showBoard || p.group !== 'Breadboard'
      }
    }
    let visibility = { wires: false, board: true }
    api.current = {
      fly,
      setWiresOnly: (on) => { visibility = { ...visibility, wires: on }; applyVisibility(visibility.wires, visibility.board) },
      setBoard: (on) => { visibility = { ...visibility, board: on }; applyVisibility(visibility.wires, visibility.board) },
    }

    let cancelled = false
    fetch(MODEL_URL)
      .then((r) => {
        if (!r.ok) throw new Error('missing')
        return r.json() as Promise<Part[]>
      })
      .then((parts) => {
        if (cancelled) return
        const loader = new STLLoader()
        for (const p of parts) {
          const geo = loader.parse(decode(p.stl_base64!))
          delete p.stl_base64
          const mat = new THREE.MeshStandardMaterial({
            color: p.color,
            roughness: 0.55,
            metalness: /metal|pins|bnc|plug$|usb_a|usb_c/.test(p.name) ? 0.5 : 0.04,
            side: THREE.DoubleSide,
          })
          const mesh = new THREE.Mesh(geo, mat)
          mesh.userData.part = p
          meshes.push(mesh)
          ;(byItem[p.item] ??= []).push(mesh)
          model.add(mesh)
        }
        applyVisibility(visibility.wires, visibility.board)
        setState('ready')
      })
      .catch(() => !cancelled && setState('missing'))

    // Hover: raycast on pointer move (once per frame), skipping faded and hidden parts
    const ray = new THREE.Raycaster()
    const ndc = new THREE.Vector2()
    let pending: PointerEvent | null = null
    const onMove = (e: PointerEvent) => { pending = e }
    const onLeave = () => {
      pending = null
      hovered = null
      paint()
      setHover(null)
      renderer.domElement.style.cursor = ''
    }
    renderer.domElement.addEventListener('pointermove', onMove)
    renderer.domElement.addEventListener('pointerleave', onLeave)
    // Wires are ~1.6 mm thick, so they also count as hovered within a few pixels of the cursor
    const RING = [[0, 0], ...Array.from({ length: 8 }, (_, i) => [6 * Math.cos((i * Math.PI) / 4), 6 * Math.sin((i * Math.PI) / 4)])]
    const pick = (e: PointerEvent) => {
      const rect = renderer.domElement.getBoundingClientRect()
      const targets = meshes.filter((m) => m.visible && (m.material as THREE.MeshStandardMaterial).opacity > 0.5)
      const cast = (dx: number, dy: number) => {
        ndc.set(((e.clientX + dx - rect.left) / rect.width) * 2 - 1, -((e.clientY + dy - rect.top) / rect.height) * 2 + 1)
        ray.setFromCamera(ndc, camera)
        return ray.intersectObjects(targets, false)[0]
      }
      const center = cast(0, 0)
      let hit = center
      if (!center || !isWire(center.object.userData.part as Part)) {
        const near = RING.slice(1).map(([dx, dy]) => cast(dx, dy))
          .filter((h): h is THREE.Intersection => !!h && isWire(h.object.userData.part as Part))
          .sort((a, b) => a.distance - b.distance)[0]
        // Prefer a nearby wire unless it lies well behind what is directly under the cursor
        if (near && (!center || near.distance <= center.distance + 15)) hit = near
      }
      const part = hit ? (hit.object.userData.part as Part) : null
      const item = part?.item ?? null
      if (item !== hovered) {
        hovered = item
        paint()
      }
      renderer.domElement.style.cursor = part ? 'help' : ''
      setHover(part ? { part, x: e.clientX - rect.left, y: e.clientY - rect.top } : null)
    }

    const resize = () => {
      const w = mount.clientWidth
      const h = mount.clientHeight
      renderer.setSize(w, h, false)
      camera.aspect = w / h
      camera.updateProjectionMatrix()
    }
    const ro = new ResizeObserver(resize)
    ro.observe(mount)
    resize()

    let frame = 0
    const loop = () => {
      if (pending) {
        pick(pending)
        pending = null
      }
      controls.update()
      renderer.render(scene, camera)
      frame = requestAnimationFrame(loop)
    }
    loop()

    return () => {
      cancelled = true
      cancelAnimationFrame(frame)
      ro.disconnect()
      renderer.domElement.removeEventListener('pointermove', onMove)
      renderer.domElement.removeEventListener('pointerleave', onLeave)
      controls.dispose()
      for (const m of meshes) {
        m.geometry.dispose()
        ;(m.material as THREE.Material).dispose()
      }
      renderer.dispose()
      mount.removeChild(renderer.domElement)
      api.current = null
    }
  }, [])

  useEffect(() => api.current?.setWiresOnly(wiresOnly), [wiresOnly])
  useEffect(() => api.current?.setBoard(board), [board])

  const tip = hover?.part
  const kind = tip ? KIND[tip.kind] : null
  const live = tip ? liveText(tip.live, reading) : null
  // Keep the tooltip inside the stage: flip left / up near the right and bottom edges
  const tipStyle = useMemo(() => {
    if (!hover || !mountRef.current) return undefined
    const w = mountRef.current.clientWidth
    const h = mountRef.current.clientHeight
    const left = hover.x > w - 320 ? hover.x - 316 : hover.x + 16
    const top = hover.y > h - 200 ? hover.y - 170 : hover.y + 16
    return { left, top }
  }, [hover])

  return (
    <div className="flex flex-col gap-4">
      <PageHeader
        title="Hardware"
        description="The sensor node exactly as it's wired: the ESP32-S3, the breadboard rails, the three sensors and every jumper wire. Hover over any part or wire to see what it does."
        actions={
          <>
            <button type="button" className={clsx('btn-quiet', wiresOnly && 'bg-ink text-card hover:bg-ink')} aria-pressed={wiresOnly} onClick={() => setWiresOnly((v) => !v)}>
              Wires only
            </button>
            <button type="button" className="btn-quiet" aria-pressed={board} onClick={() => setBoard((v) => !v)}>
              {board ? 'Hide breadboard' : 'Show breadboard'}
            </button>
            <button type="button" className="btn-quiet" onClick={() => api.current?.fly(TOP)}>Top view</button>
            <button type="button" className="btn-quiet" onClick={() => api.current?.fly(ESP)}>Zoom to ESP32</button>
            <button type="button" className="btn-quiet" onClick={() => api.current?.fly(HOME)}>Reset view</button>
          </>
        }
      />

      <section className="card relative overflow-hidden p-0" aria-label="3D model of the wired sensor node">
        <div ref={mountRef} className="h-[min(72vh,720px)] min-h-[440px] w-full bg-[#EEF1EC]" />

        {state !== 'ready' && (
          <div className="absolute inset-0 grid place-items-center text-sm text-muted">
            {state === 'loading' ? 'Loading the 3D model…' : 'Model not found. Run: python cad/wiring_bench.py, then python cad/pack_viewer.py --set wiring --frontend'}
          </div>
        )}

        {tip && tipStyle && (
          <div
            role="tooltip"
            className="pointer-events-none absolute z-10 w-[300px] rounded-tile bg-card p-3.5 shadow-card ring-1 ring-black/5"
            style={tipStyle}
          >
            <div className="flex items-start justify-between gap-2">
              <p className="text-[15px] font-semibold leading-snug text-ink">{tip.title}</p>
              {kind && <span className={clsx('chip shrink-0 text-[11px]', kind.className)}>{kind.label}</span>}
            </div>
            {tip.from && (
              <p className="num mt-2 flex flex-wrap items-center gap-1.5 text-[13px] font-medium text-ink">
                <span className="rounded bg-tile px-1.5 py-0.5">{tip.from}</span>
                <span aria-hidden="true" className="text-muted">→</span>
                <span className="sr-only">to</span>
                <span className="rounded bg-tile px-1.5 py-0.5">{tip.to}</span>
              </p>
            )}
            <p className="mt-2 text-[13px] leading-relaxed text-muted">{tip.info}</p>
            {live && (
              <p className="num mt-2 flex items-center gap-1.5 border-t border-line pt-2 text-[13px] font-semibold text-leaf-deep">
                <span className="h-1.5 w-1.5 rounded-full bg-leaf" />
                {source === 'simulated' ? 'Simulated' : 'Live'}: {live}
              </p>
            )}
          </div>
        )}

        <div className="pointer-events-none absolute bottom-3 left-3 flex flex-wrap items-center gap-x-3 gap-y-1 rounded-tile bg-card/90 px-3 py-2 text-xs text-muted shadow-card">
          {LEGEND.map((l) => (
            <span key={l.label} className="flex items-center gap-1.5">
              <span className="h-2.5 w-4 rounded-sm" style={{ background: l.color }} />
              {l.label}
            </span>
          ))}
        </div>
        <p className="pointer-events-none absolute bottom-3 right-3 hidden rounded-tile bg-card/90 px-3 py-2 text-xs text-muted shadow-card sm:block">
          Drag to rotate · scroll to zoom · right-drag to pan
        </p>
      </section>
    </div>
  )
}
