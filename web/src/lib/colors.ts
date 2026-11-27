import { useEffect, useState } from 'react'
import { api, type ColorCatalog } from './api'

let cache: ColorCatalog | null = null
let pending: Promise<ColorCatalog> | null = null

function load(): Promise<ColorCatalog> {
  if (cache) return Promise.resolve(cache)
  pending ??= api.colors().then((r) => (cache = r.catalog))
  return pending
}

/** Source color catalog (code → RGB). Codes absent from it have no RGB in the source. */
export function useColorCatalog(): ColorCatalog | null {
  const [catalog, setCatalog] = useState<ColorCatalog | null>(cache)
  useEffect(() => {
    if (catalog) return
    let alive = true
    load()
      .then((c) => alive && setCatalog(c))
      .catch(() => undefined)
    return () => {
      alive = false
    }
  }, [catalog])
  return catalog
}

export const UNKNOWN_FILL = 'url(#kv-unknown)'

export function codeFill(code: string, catalog: ColorCatalog | null): string | null {
  const entry = catalog?.[code]
  if (!entry) return null
  const [r, g, b] = entry.rgb.map((x) => Math.round(x * 255))
  return `rgb(${r}, ${g}, ${b})`
}
