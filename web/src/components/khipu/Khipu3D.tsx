import { OrbitControls } from '@react-three/drei'
import { Canvas } from '@react-three/fiber'
import { useMemo } from 'react'
import * as THREE from 'three'
import type { CordRow, Knot } from '../../lib/api'
import { useColorCatalog } from '../../lib/colors'

const UNKNOWN = '#7c6f64'
const SCALE = 0.05 // world units per cm

interface Props {
  cords: CordRow[]
  knots?: Record<string, Knot[]>
  selected?: number | null
  onSelect?: (i: number) => void
}

/**
 * Schematic 3D view. Cords hang from a straight primary cord in observed
 * ordinal order; a gentle deterministic curve (no physics) separates them.
 * Lengths use observed length_cm; missing/non-positive lengths use 20 cm and
 * are drawn translucent. Colors: first code of each interval; codes without
 * RGB in the source catalog are neutral gray.
 */
export default function Khipu3D({ cords, knots, selected, onSelect }: Props) {
  const catalog = useColorCatalog()
  const spacing = 0.16
  const width = cords.length * spacing

  const items = useMemo(
    () =>
      cords.map((c, i) => {
        const real = c.length_cm && c.length_cm > 0 ? c.length_cm : null
        const len = (real ?? 20) * SCALE
        const x = i * spacing - width / 2
        const sway = Math.sin(i * 0.7) * 0.08
        const curve = new THREE.CatmullRomCurve3([
          new THREE.Vector3(x, 0, 0),
          new THREE.Vector3(x + sway * 0.3, -len * 0.35, sway),
          new THREE.Vector3(x + sway * 0.6, -len * 0.7, sway * 1.4),
          new THREE.Vector3(x + sway, -len, sway * 1.6),
        ])
        const codes = c.color_intervals.map((e) => (e.match(/[A-Za-z0-9]+/g) ?? [])[0]).filter(Boolean)
        return { c, i, real, len, curve, codes }
      }),
    [cords, width],
  )

  const midY = -(items.reduce((acc, it) => acc + it.len, 0) / Math.max(1, items.length)) / 2
  const camZ = Math.max(4, width * 0.9)

  const colorOf = (code: string | undefined) => {
    const rgb = code ? catalog?.[code]?.rgb : undefined
    return rgb ? new THREE.Color(rgb[0], rgb[1], rgb[2]) : new THREE.Color(UNKNOWN)
  }

  return (
    <div className="h-[460px] overflow-hidden rounded-md border border-border bg-canvas">
      <Canvas camera={{ position: [0, midY, camZ], fov: 45 }} dpr={[1, 2]}>
        <color attach="background" args={['#1d2021']} />
        <ambientLight intensity={0.55} />
        <directionalLight position={[3, 4, 5]} intensity={1.1} />
        <mesh rotation={[0, 0, Math.PI / 2]}>
          <cylinderGeometry args={[0.035, 0.035, width + 0.6, 12]} />
          <meshStandardMaterial color="#bdae93" roughness={0.9} />
        </mesh>
        {items.map(({ c, i, real, len, curve, codes }) => {
          const segs = Math.max(1, codes.length)
          return (
            <group key={c.uid} onClick={() => onSelect?.(i)}>
              {Array.from({ length: segs }).map((_, s) => {
                const pts = curve.getPoints(24).slice(Math.floor((s * 24) / segs), Math.ceil(((s + 1) * 24) / segs) + 1)
                const sub = new THREE.CatmullRomCurve3(pts)
                return (
                  <mesh key={s}>
                    <tubeGeometry args={[sub, 16, selected === i ? 0.03 : 0.02, 6, false]} />
                    <meshStandardMaterial
                      color={c.color ? colorOf(codes[s]) : new THREE.Color('#3c3836')}
                      transparent={real === null}
                      opacity={real === null ? 0.45 : 1}
                      emissive={selected === i ? new THREE.Color('#fabd2f') : new THREE.Color(0)}
                      emissiveIntensity={selected === i ? 0.35 : 0}
                      roughness={0.85}
                    />
                  </mesh>
                )
              })}
              {knots?.[c.uid]?.map((k, ki) => {
                if (k.cluster_start_cm === null) return null
                const t = Math.min(1, (k.cluster_start_cm * SCALE) / len)
                const p = curve.getPoint(t)
                const long = (k.type ?? '').toUpperCase() === 'L'
                return (
                  <mesh key={ki} position={[p.x, p.y - (k.ordinal ?? 0) * 0.006, p.z]} scale={long ? [1, 1.8, 1] : [1, 1, 1]}>
                    <sphereGeometry args={[0.032, 10, 10]} />
                    <meshStandardMaterial color={long ? '#fabd2f' : '#ebdbb2'} roughness={0.6} />
                  </mesh>
                )
              })}
            </group>
          )
        })}
        <OrbitControls enableDamping makeDefault target={[0, midY, 0]} />
      </Canvas>
    </div>
  )
}
