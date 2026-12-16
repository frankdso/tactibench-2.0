import { afterEach, describe, expect, it, vi } from 'vitest'
import { API_HINT, post } from './api'

const reply = (status: number, text: string) =>
  vi.fn().mockResolvedValue({ ok: status < 400, status, text: () => Promise.resolve(text) })

afterEach(() => vi.unstubAllGlobals())

describe('api client', () => {
  it('returns the data on success', async () => {
    vi.stubGlobal('fetch', reply(201, '{"labelled": 3}'))
    expect(await post('/api/review/labels', {})).toEqual({ ok: true, data: { labelled: 3 } })
  })

  it("passes on the API's own error", async () => {
    vi.stubGlobal('fetch', reply(409, '{"error": "phrasing 0 has changed"}'))
    expect(await post('/api/entries/x/audits', {})).toEqual({ ok: false, message: 'phrasing 0 has changed' })
  })

  it('says how to start the API when nothing answers', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new TypeError('failed')))
    expect(await post('/api/x', {})).toEqual({ ok: false, message: API_HINT })
    vi.stubGlobal('fetch', reply(500, 'proxy error'))
    expect(await post('/api/x', {})).toEqual({ ok: false, message: API_HINT })
    vi.stubGlobal('fetch', reply(200, '{"offline": true}'))
    expect(await post('/api/x', {})).toEqual({ ok: false, message: API_HINT })
  })
})
