import { describe, expect, it, vi } from 'vitest'
import { ApiError, api } from './api'

function mockFetch(impl: () => Promise<Response>) {
  return vi.spyOn(globalThis, 'fetch').mockImplementation(impl)
}

describe('api client', () => {
  it('returns parsed JSON on success', async () => {
    mockFetch(async () => Response.json({ status: 'ok', version: '0.1.0' }))
    await expect(api.health()).resolves.toMatchObject({ status: 'ok', version: '0.1.0' })
  })

  it('maps the backend error envelope to ApiError', async () => {
    mockFetch(async () =>
      Response.json(
        { error: { code: 'not_found', message: 'Nope', details: {}, request_id: 'r1' } },
        { status: 404 },
      ),
    )
    const error = await api.health().catch((e: unknown) => e)
    expect(error).toBeInstanceOf(ApiError)
    expect(error).toMatchObject({ status: 404, code: 'not_found', requestId: 'r1' })
  })

  it('handles non-envelope errors', async () => {
    mockFetch(async () => new Response('boom', { status: 502, statusText: 'Bad Gateway' }))
    await expect(api.health()).rejects.toMatchObject({ status: 502, code: 'http_502' })
  })

  it('reports network failures', async () => {
    mockFetch(async () => {
      throw new TypeError('fetch failed')
    })
    await expect(api.health()).rejects.toMatchObject({ status: 0, code: 'network_error' })
  })
})
