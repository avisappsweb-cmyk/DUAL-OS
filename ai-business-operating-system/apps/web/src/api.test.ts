import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { api, getCookie, normalizeApiBase } from './api'

beforeEach(() => {
  vi.stubGlobal('document', { cookie: 'aibios_csrf=test-csrf' })
  vi.stubGlobal('localStorage', { getItem: vi.fn(() => 'business-1') })
})

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('api client', () => {
  it('reads the CSRF cookie', () => {
    expect(getCookie('aibios_csrf')).toBe('test-csrf')
  })

  it('normalizes the API base URL', () => {
    expect(normalizeApiBase('https://api.example.com/')).toBe('https://api.example.com')
    expect(normalizeApiBase('https://api.example.com/api/')).toBe('https://api.example.com')
  })

  it('sends tenant and CSRF headers with credentials', async () => {
    const fetchMock = vi.fn((_input: RequestInfo | URL, _init?: RequestInit) => Promise.resolve(new Response(JSON.stringify({ ok: true }), { status: 200, headers: { 'Content-Type': 'application/json' } })))
    vi.stubGlobal('fetch', fetchMock)
    await api('/customers', { method: 'POST', body: JSON.stringify({ name: 'Ada' }) })
    const [path, options] = fetchMock.mock.calls[0]
    const headers = new Headers(options?.headers)
    expect(path).toBe('/api/customers')
    expect(headers.get('X-CSRF-Token')).toBe('test-csrf')
    expect(headers.get('X-Business-ID')).toBe('business-1')
    expect(headers.get('Content-Type')).toBe('application/json')
    expect(options?.credentials).toBe('include')
  })

  it('surfaces provider validation details', async () => {
    vi.stubGlobal('fetch', vi.fn(() => Promise.resolve(new Response(JSON.stringify({ detail: 'Consent required' }), { status: 403, headers: { 'Content-Type': 'application/json' } }))))
    await expect(api('/calls', { method: 'POST', body: '{}' })).rejects.toThrow('Consent required')
  })

  it('reports HTML responses instead of leaking a JSON parse error', async () => {
    vi.stubGlobal('fetch', vi.fn(() => Promise.resolve(new Response('<!doctype html><html></html>', { status: 200, headers: { 'Content-Type': 'text/html' } }))))
    await expect(api('/auth/login', { method: 'POST', body: '{}' })).rejects.toThrow('HTML instead of JSON')
  })
})
