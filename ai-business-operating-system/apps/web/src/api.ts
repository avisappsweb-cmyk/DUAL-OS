import { Capacitor } from '@capacitor/core'

let nativeToken = ''
let nativeCsrf = ''

export const isNative = Capacitor.isNativePlatform()
const apiBase = import.meta.env.VITE_API_BASE_URL || ''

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

export async function api<T>(path: string, options: RequestInit = {}): Promise<T> {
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
  const response = await fetch(`${apiBase}/api${path}`, { ...options, headers, credentials: 'include' })
  if (!response.ok) {
    let detail = `Request failed with status ${response.status}`
    try {
      const body = await response.json()
      if (typeof body.detail === 'string') detail = body.detail
      else if (Array.isArray(body.detail)) detail = body.detail.map((item: any) => item.msg).join(', ')
    } catch {
      detail = await response.text()
    }
    throw new Error(detail)
  }
  if (response.status === 204) return undefined as T
  return response.json()
}

export function jsonBody(value: unknown): BodyInit {
  return JSON.stringify(value)
}
