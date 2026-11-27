import { useCallback, useEffect, useRef, useState } from 'react'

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
    loaderRef
      .current(controller.signal)
      .then((data) => {
        if (!controller.signal.aborted) setSettled({ key, status: 'success', data })
      })
      .catch((error: unknown) => {
        if (controller.signal.aborted) return
        const err = error instanceof Error ? error : new Error(String(error))
        setSettled({ key, status: 'error', error: err })
      })
    return () => controller.abort()
  }, [key])

  const reload = useCallback(() => setNonce((n) => n + 1), [])

  if (!settled || settled.key !== key) return { status: 'loading', reload }
  if (settled.status === 'success') return { status: 'success', data: settled.data, reload }
  return { status: 'error', error: settled.error, reload }
}
