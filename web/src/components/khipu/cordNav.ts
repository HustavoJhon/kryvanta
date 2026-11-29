import type { CordRow } from '../../lib/api'

/** Keyboard navigation over cords (pure, exported for tests).
 *
 * ← / ↑ previous cord · → / ↓ next cord · Home / End first / last ·
 * PageUp / PageDown first cord of the previous / next validated group.
 * Returns ``undefined`` when the key is not handled.
 */
export function nextCordIndex(key: string, current: number | null, cords: CordRow[]): number | null | undefined {
  const n = cords.length
  if (n === 0) return undefined
  const cur = current ?? -1
  switch (key) {
    case 'ArrowRight':
    case 'ArrowDown':
      return Math.min(n - 1, cur + 1)
    case 'ArrowLeft':
    case 'ArrowUp':
      return cur < 0 ? 0 : Math.max(0, cur - 1)
    case 'Home':
      return 0
    case 'End':
      return n - 1
    case 'PageDown': {
      const g = cur >= 0 ? cords[cur].group_index : null
      for (let i = cur + 1; i < n; i++) if (cords[i].group_index !== g && cords[i].group_index !== null) return i
      return n - 1
    }
    case 'PageUp': {
      const g = cur >= 0 ? cords[cur].group_index : null
      let i = cur - 1
      while (i >= 0 && cords[i].group_index === g) i--
      if (i < 0) return 0
      const prevGroup = cords[i].group_index
      while (i > 0 && cords[i - 1].group_index === prevGroup) i--
      return i
    }
    case 'Escape':
      return null
    default:
      return undefined
  }
}

/** Text announced to screen readers for a cord (observed values only). */
export function describeCord(c: CordRow, total: number): string {
  const parts = [
    `Cuerda ${c.index + 1} de ${total}`,
    `ordinal ${c.ordinal ?? 'sin registro'}`,
    c.group_index === null ? 'sin grupo validado' : `grupo ${c.group_index + 1}`,
    c.color ? `color ${c.color}` : 'sin color registrado',
    c.value === null ? 'valor no derivable' : `valor ${c.value}`,
  ]
  if (c.is_sum_cord) parts.push('cuerda suma')
  if (c.is_group_sum) parts.push('igual al total de otro grupo')
  if (c.incidents.length) parts.push(`incidencias ${c.incidents.join(', ')}`)
  return parts.join(', ')
}
