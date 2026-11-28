import { useCallback, useEffect, useRef, useState } from 'react'
import { ApiError } from './api'

export type AsyncState<T> =
  | { status: 'loading'; data?: undefined; error?: undefined }
  | { status: 'success'; data: T; error?: undefined }
  | { status: 'error'; data?: undefined; error: Error }

type Settled<T> = { key: string } & (
  | { status: 'success'; data: T }
  | { status: 'error'; error: Error }
)

/**
 * Run an async loader on mount, whenever `deps` change and on `reload()`.
 * Stale requests are aborted; loading is derived, never set inside the effect.
 */
export function useAsync<T>(
  loader: (signal: AbortSignal) => Promise<T>,
  deps: readonly unknown[] = [],
): AsyncState<T> & { reload: () => void } {
  const [nonce, setNonce] = useState(0)
  const [settled, setSettled] = useState<Settled<T> | null>(null)
  const loaderRef = useRef(loader)
  useEffect(() => {
    loaderRef.current = loader
  })

  const key = JSON.stringify([nonce, ...deps])

  useEffect(() => {
    const controller = new AbortController()
    let retryTimer: ReturnType<typeof setTimeout> | undefined
    loaderRef
      .current(controller.signal)
      .then((data) => {
        if (!controller.signal.aborted) setSettled({ key, status: 'success', data })
      })
      .catch((error: unknown) => {
        if (controller.signal.aborted) return
        if (error instanceof ApiError && error.code === 'computing') {
          // Long server-side computation: stay in "loading" and retry later.
          const wait = Number(error.details.retry_after_s ?? 10) * 1000
          retryTimer = setTimeout(() => setNonce((n) => n + 1), Math.min(30_000, Math.max(2_000, wait)))
          return
        }
        const err = error instanceof Error ? error : new Error(String(error))
        setSettled({ key, status: 'error', error: err })
      })
    return () => {
      controller.abort()
      if (retryTimer) clearTimeout(retryTimer)
    }
  }, [key])

  const reload = useCallback(() => setNonce((n) => n + 1), [])

  if (!settled || settled.key !== key) return { status: 'loading', reload }
  if (settled.status === 'success') return { status: 'success', data: settled.data, reload }
  return { status: 'error', error: settled.error, reload }
}
