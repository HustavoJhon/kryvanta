export const pct = (x: number | null | undefined, digits = 0) =>
  x === null || x === undefined || Number.isNaN(x) ? '—' : `${(x * 100).toFixed(digits)}%`

export const num = (x: number | null | undefined, digits = 2) =>
  x === null || x === undefined || Number.isNaN(x)
    ? '—'
    : Number.isInteger(x)
      ? x.toLocaleString('es')
      : x.toLocaleString('es', { maximumFractionDigits: digits })

export const pval = (p: number | null | undefined) =>
  p === null || p === undefined ? '—' : p < 0.001 ? p.toExponential(1) : p.toFixed(3)

export const fmtValue = (v: unknown): string => {
  if (v === null || v === undefined) return '—'
  if (typeof v === 'number') return num(v, 3)
  if (typeof v === 'boolean') return v ? 'sí' : 'no'
  if (Array.isArray(v)) return v.length > 6 ? `[${v.slice(0, 6).map(fmtValue).join(', ')}, …]` : `[${v.map(fmtValue).join(', ')}]`
  if (typeof v === 'object') return JSON.stringify(v)
  return String(v)
}
