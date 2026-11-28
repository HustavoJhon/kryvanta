import { act, renderHook, waitFor } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'
import { ApiError } from './api'
import { useAsync } from './useAsync'

describe('useAsync', () => {
  it('goes from loading to success', async () => {
    const { result } = renderHook(() => useAsync(async () => 42))
    expect(result.current.status).toBe('loading')
    await waitFor(() => expect(result.current.status).toBe('success'))
    expect(result.current.data).toBe(42)
  })

  it('captures errors and reloads', async () => {
    const loader = vi.fn().mockRejectedValueOnce(new Error('fail')).mockResolvedValueOnce('ok')
    const { result } = renderHook(() => useAsync(loader))
    await waitFor(() => expect(result.current.status).toBe('error'))
    expect(result.current.error?.message).toBe('fail')

    act(() => result.current.reload())
    expect(result.current.status).toBe('loading')
    await waitFor(() => expect(result.current.data).toBe('ok'))
  })
})

describe('useAsync with server-side computation', () => {
  it('stays loading and retries while the server answers "computing"', async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true })
    const computing = new ApiError(503, { code: 'computing', message: 'busy', details: { retry_after_s: 2 }, request_id: null })
    const loader = vi.fn().mockRejectedValueOnce(computing).mockResolvedValueOnce('ready')
    const { result } = renderHook(() => useAsync(loader))
    await act(async () => {
      await vi.advanceTimersByTimeAsync(10)
    })
    expect(result.current.status).toBe('loading')
    await act(async () => {
      await vi.advanceTimersByTimeAsync(2100)
    })
    await waitFor(() => expect(result.current.data).toBe('ready'))
    expect(loader).toHaveBeenCalledTimes(2)
    vi.useRealTimers()
  })
})
