import { Capacitor } from '@capacitor/core'

let nativeToken = ''
let nativeCsrf = ''

export const isNative = Capacitor.isNativePlatform()

export function normalizeApiBase(value: string): string {
  const trimmed = value.trim().replace(/\/+$/, '')
  return trimmed.toLowerCase().endsWith('/api') ? trimmed.slice(0, -4) : trimmed
}

const apiBase = normalizeApiBase(import.meta.env.VITE_API_BASE_URL || '')

export function setNativeSession(token: string, csrf: string) {
  nativeToken = token
  nativeCsrf = csrf
}

export function clearNativeSession() {
  nativeToken = ''
  nativeCsrf = ''
}

export function getCookie(name: string): string {
  const entry = document.cookie.split('; ').find((item) => item.startsWith(`${name}=`))
  return entry ? decodeURIComponent(entry.split('=').slice(1).join('=')) : ''
}

function responseDetail(body: any, status: number): string {
  if (typeof body?.detail === 'string') return body.detail
  if (Array.isArray(body?.detail)) return body.detail.map((item: any) => item.msg).join(', ')
  return `Request failed with status ${status}`
}

export async function api<T>(path: string, options: RequestInit = {}): Promise<T> {
  if (isNative && !apiBase) {
    throw new Error('Android API URL is not configured. Set VITE_API_BASE_URL to your HTTPS backend URL and rebuild the APK.')
  }
  const method = (options.method || 'GET').toUpperCase()
  const headers = new Headers(options.headers)
  if (options.body && typeof options.body === 'string' && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json')
  }
  const businessId = localStorage.getItem('aibios_business')
  if (businessId) headers.set('X-Business-ID', businessId)
  if (isNative) {
    headers.set('X-Client-Platform', 'native')
    if (nativeToken) headers.set('Authorization', `Bearer ${nativeToken}`)
    if (nativeCsrf) headers.set('X-CSRF-Token', nativeCsrf)
  } else if (!['GET', 'HEAD', 'OPTIONS'].includes(method)) {
    const csrf = getCookie('aibios_csrf')
    if (csrf) headers.set('X-CSRF-Token', csrf)
  }
  let response: Response
  try {
    response = await fetch(`${apiBase}/api${path}`, { ...options, headers, credentials: 'include' })
  } catch {
    throw new Error(isNative ? 'Cannot reach the API. Check VITE_API_BASE_URL, HTTPS, and backend availability.' : 'Unable to reach the API. Check the backend and /api proxy.')
  }
  const text = await response.text()
  let body: any = null
  let invalidJson = false
  if (text) {
    try {
      body = JSON.parse(text)
    } catch {
      invalidJson = true
    }
  }
  if (!response.ok) {
    if (invalidJson) {
      const contentType = response.headers.get('Content-Type') || 'non-JSON'
      throw new Error(`API returned ${response.status} ${contentType}. Check VITE_API_BASE_URL and the /api reverse proxy.`)
    }
    throw new Error(responseDetail(body, response.status))
  }
  if (response.status === 204) return undefined as T
  if (invalidJson) {
    throw new Error('API returned HTML instead of JSON. Check VITE_API_BASE_URL and the /api reverse proxy.')
  }
  if (!text) throw new Error('API returned an empty response.')
  return body as T
}

export function jsonBody(value: unknown): BodyInit {
  return JSON.stringify(value)
}
