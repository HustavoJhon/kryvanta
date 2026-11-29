import { useEffect, useId, useMemo, useRef, type KeyboardEvent } from 'react'
import { describeCord, nextCordIndex } from './cordNav'
import type { CordRow, Knot } from '../../lib/api'
import { codeFill, UNKNOWN_FILL, useColorCatalog } from '../../lib/colors'
import { UnknownPatternDef } from './UnknownPattern'

export type PositionMode = 'ordinal' | 'physical'

interface Props {
  cords: CordRow[]
  knots?: Record<string, Knot[]>
  selected?: number | null
  onSelect?: (index: number | null) => void
  spacing?: number
  mode?: PositionMode
  highlight?: Set<number>
  compact?: boolean
}

const TOP = 34
const MAX_LEN_PX = 230
const DEFAULT_LEN_CM = 20

/** Color segments of one cord: intervals top→bottom; compound expressions as side-by-side stripes. */
function CordColor({
  cord,
  x,
  y,
  w,
  h,
}: {
  cord: CordRow
  x: number
  y: number
  w: number
  h: number
}) {
  const catalog = useColorCatalog()
  if (!cord.color || cord.color_intervals.length === 0) {
    return <rect x={x} y={y} width={w} height={h} fill="none" stroke="#665c54" strokeDasharray="2 2" />
  }
  const segH = h / cord.color_intervals.length
  return (
    <g>
      {cord.color_intervals.map((expr, si) => {
        const codes = expr.match(/[A-Za-z0-9]+/g) ?? []
        const stripeW = w / Math.max(1, codes.length)
        return codes.map((code, ci) => (
          <rect
            key={`${si}-${ci}`}
            x={x + ci * stripeW}
            y={y + si * segH}
            width={stripeW}
            height={segH}
            fill={codeFill(code, catalog) ?? UNKNOWN_FILL}
          />
        ))
      })}
    </g>
  )
}

function KnotMark({ knot, cx, cy }: { knot: Knot; cx: number; cy: number }) {
  const t = (knot.type ?? '').toUpperCase()
  if (t === 'L')
    return <ellipse cx={cx} cy={cy} rx={3.2} ry={2 + Math.min(6, knot.turns ?? 2)} fill="#1d2021" stroke="#fabd2f" strokeWidth={1} />
  if (t === 'E') return <path d={`M${cx} ${cy - 4} L${cx + 3.5} ${cy} L${cx} ${cy + 4} L${cx - 3.5} ${cy} Z`} fill="#1d2021" stroke="#8ec07c" strokeWidth={1} />
  return <circle cx={cx} cy={cy} r={2.4} fill="#1d2021" stroke="#ebdbb2" strokeWidth={1} />
}

export function KhipuStrip({
  cords,
  knots,
  selected = null,
  onSelect,
  spacing = 14,
  mode = 'ordinal',
  highlight,
  compact = false,
}: Props) {
  const geom = useMemo(() => {
    const lengths = cords.map((c) => (c.length_cm && c.length_cm > 0 ? c.length_cm : null))
    const maxLen = Math.max(DEFAULT_LEN_CM, ...lengths.filter((l): l is number => l !== null))
    const scale = (compact ? MAX_LEN_PX * 0.55 : MAX_LEN_PX) / maxLen
    const attach = cords.map((c) => c.attach_cm)
    const physicalUsable =
      attach.filter((a) => a !== null).length > 1 && new Set(attach.filter((a) => a !== null)).size > 1
    const minA = Math.min(...attach.filter((a): a is number => a !== null))
    const maxA = Math.max(...attach.filter((a): a is number => a !== null))
    const width = Math.max(320, cords.length * spacing + 40)
    const xs = cords.map((c, i) => {
      if (mode === 'physical' && physicalUsable && c.attach_cm !== null) {
        return 20 + ((c.attach_cm - minA) / Math.max(1e-9, maxA - minA)) * (width - 40)
      }
      return 20 + i * spacing + spacing / 2
    })
    return { lengths, scale, xs, width, physicalUsable }
  }, [cords, spacing, mode, compact])

  const cordW = Math.max(3, Math.min(8, spacing * 0.5))
  const baseId = useId()
  const scroller = useRef<HTMLDivElement>(null)
  const interactive = Boolean(onSelect)

  // Keep the selected cord visible when it changes (keyboard or pointer).
  useEffect(() => {
    if (selected === null || !scroller.current) return
    const x = geom.xs[selected]
    const el = scroller.current
    if (x < el.scrollLeft + 24 || x > el.scrollLeft + el.clientWidth - 24) {
      el.scrollLeft = Math.max(0, x - el.clientWidth / 2)
    }
  }, [selected, geom.xs])

  const onKeyDown = (e: KeyboardEvent<HTMLDivElement>) => {
    if (!onSelect) return
    const next = nextCordIndex(e.key, selected, cords)
    if (next === undefined) return
    e.preventDefault()
    onSelect(next)
  }
  const height = TOP + (compact ? MAX_LEN_PX * 0.55 : MAX_LEN_PX) + (compact ? 24 : 56)

  // group bands (validated groups only)
  const bands: { gi: number; x0: number; x1: number }[] = []
  cords.forEach((c, i) => {
    if (c.group_index === null) return
    const last = bands[bands.length - 1]
    if (last && last.gi === c.group_index) last.x1 = geom.xs[i]
    else bands.push({ gi: c.group_index, x0: geom.xs[i], x1: geom.xs[i] })
  })

  return (
    <div
      ref={scroller}
      className="overflow-x-auto rounded-md border border-border bg-canvas focus-visible:outline-2 focus-visible:outline-accent"
      tabIndex={interactive ? 0 : undefined}
      role={interactive ? 'listbox' : undefined}
      aria-label={
        interactive
          ? `Cuerdas colgantes (${cords.length}). Flechas: cuerda anterior o siguiente; Re Pág / Av Pág: grupo; Inicio / Fin.`
          : undefined
      }
      aria-activedescendant={interactive && selected !== null ? `${baseId}-cord-${selected}` : undefined}
      onKeyDown={onKeyDown}
    >
      {interactive && (
        <p className="sr-only" aria-live="polite" data-testid="cord-announcer">
          {selected !== null && cords[selected] ? describeCord(cords[selected], cords.length) : ''}
        </p>
      )}
      <svg
        width={geom.width}
        height={height}
        role={interactive ? 'presentation' : 'img'}
        aria-label={interactive ? undefined : `Representación de ${cords.length} cuerdas colgantes`}
        onMouseLeave={() => onSelect?.(selected)}
      >
        <defs>
          <UnknownPatternDef />
        </defs>
        {bands.map((b, k) => (
          <g key={`${b.gi}-${k}`}>
            <rect
              x={b.x0 - spacing / 2 + 1}
              y={TOP - 6}
              width={b.x1 - b.x0 + spacing - 2}
              height={height - TOP}
              fill={k % 2 ? '#282828' : '#32302f'}
              opacity={0.55}
            />
            {!compact && (k === 0 || b.x0 - bands[k - 1].x0 >= 22) && (
              <text x={b.x0 - spacing / 2 + 4} y={TOP - 10} className="fill-ink-subtle font-mono" fontSize={9}>
                G{b.gi + 1}
              </text>
            )}
          </g>
        ))}
        {/* primary cord */}
        <line x1={8} x2={geom.width - 8} y1={TOP} y2={TOP} stroke="#bdae93" strokeWidth={3} strokeLinecap="round" />
        {cords.map((c, i) => {
          const x = geom.xs[i]
          const realLen = geom.lengths[i]
          const h = (realLen ?? DEFAULT_LEN_CM) * geom.scale
          const isSel = selected === i
          const dim = highlight && !highlight.has(i)
          return (
            <g
              key={c.uid}
              id={`${baseId}-cord-${i}`}
              role={interactive ? 'option' : undefined}
              aria-selected={interactive ? isSel : undefined}
              aria-label={interactive ? describeCord(c, cords.length) : undefined}
              onMouseEnter={() => onSelect?.(i)}
              onClick={() => onSelect?.(i)}
              className="cursor-pointer"
              opacity={dim ? 0.25 : 1}
            >
              <rect x={x - spacing / 2} y={TOP} width={spacing} height={h + 30} fill="transparent" />
              <g opacity={realLen === null ? 0.55 : 1}>
                <CordColor cord={c} x={x - cordW / 2} y={TOP + 2} w={cordW} h={h} />
              </g>
              {realLen === null && (
                <rect x={x - cordW / 2} y={TOP + 2} width={cordW} height={h} fill="none" stroke="#fe8019" strokeDasharray="1 2" />
              )}
              {knots?.[c.uid]?.map((k, ki) =>
                k.cluster_start_cm !== null ? (
                  <KnotMark key={ki} knot={k} cx={x} cy={TOP + 2 + Math.min(h, k.cluster_start_cm * geom.scale) + (k.ordinal ?? 0) * 0.5} />
                ) : null,
              )}
              {(c.is_sum_cord || c.is_group_sum) && (
                <path d={`M${x - 4} ${TOP - 8} L${x + 4} ${TOP - 8} L${x} ${TOP - 2} Z`} fill={c.is_group_sum ? '#d3869b' : '#fabd2f'} />
              )}
              {isSel && (
                <rect x={x - spacing / 2 + 0.5} y={TOP - 4} width={spacing - 1} height={h + 10} fill="none" stroke="#fabd2f" strokeWidth={1.2} rx={2} />
              )}
              {!compact && (
                <text
                  x={x}
                  y={TOP + h + 10}
                  transform={`rotate(90 ${x} ${TOP + h + 10})`}
                  fontSize={9}
                  className={c.value === null ? 'fill-ink-subtle font-mono' : 'fill-gb-fg3 font-mono'}
                >
                  {c.value === null ? '∅' : c.value}
                </text>
              )}
            </g>
          )
        })}
      </svg>
    </div>
  )
}

export function StripLegend() {
  return (
    <div className="flex flex-wrap gap-x-4 gap-y-1 text-[11px] text-ink-muted">
      <span className="inline-flex items-center gap-1.5">
        <svg width="10" height="8"><path d="M1 1 L9 1 L5 7 Z" fill="#fabd2f" /></svg>Cuerda suma (bloque adyacente)
      </span>
      <span className="inline-flex items-center gap-1.5">
        <svg width="10" height="8"><path d="M1 1 L9 1 L5 7 Z" fill="#d3869b" /></svg>Igual al total de otro grupo
      </span>
      <span className="inline-flex items-center gap-1.5">
        <svg width="12" height="12"><circle cx="6" cy="6" r="3" fill="#1d2021" stroke="#ebdbb2" /></svg>Nudo simple
      </span>
      <span className="inline-flex items-center gap-1.5">
        <svg width="12" height="14"><ellipse cx="6" cy="7" rx="3" ry="5" fill="#1d2021" stroke="#fabd2f" /></svg>Nudo largo
      </span>
      <span className="inline-flex items-center gap-1.5">
        <svg width="12" height="12"><path d="M6 1 L10 6 L6 11 L2 6 Z" fill="#1d2021" stroke="#8ec07c" /></svg>Ocho
      </span>
      <span className="inline-flex items-center gap-1.5">
        <svg width="12" height="12">
          <defs><UnknownPatternDef /></defs>
          <rect width="12" height="12" fill={UNKNOWN_FILL} />
        </svg>
        Código sin RGB en el catálogo fuente
      </span>
      <span>
        <span className="font-mono">∅</span> valor no derivable (NULL, no cero)
      </span>
      <span className="w-full text-ink-subtle">
        Teclado: <kbd className="font-mono">Tab</kbd> para enfocar las cuerdas, <kbd className="font-mono">← →</kbd> cuerda,{' '}
        <kbd className="font-mono">Re Pág / Av Pág</kbd> grupo, <kbd className="font-mono">Inicio / Fin</kbd>,{' '}
        <kbd className="font-mono">Esc</kbd> quitar selección.
      </span>
      <span className="inline-flex items-center gap-1.5">
        <svg width="12" height="12"><rect x="3" y="1" width="6" height="10" fill="none" stroke="#fe8019" strokeDasharray="1 2" /></svg>
        Longitud no positiva o ausente (dibujada con longitud nominal)
      </span>
    </div>
  )
}
