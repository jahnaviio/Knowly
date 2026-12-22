const API_BASE = (import.meta.env.VITE_API_BASE_URL ?? 'http://127.0.0.1:8000').replace(/\/+$/, '')

export async function api<T>(path: string, options?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers: {
      ...(options?.body instanceof FormData ? {} : { 'Content-Type': 'application/json' }),
      ...options?.headers,
    },
  })

  if (!response.ok) {
    let detail = 'The request could not be completed.'
    try {
      const payload = await response.json()
      detail = typeof payload.detail === 'string' ? payload.detail : payload.detail?.message ?? detail
    } catch {
      // Keep the safe fallback message.
    }
    throw new Error(detail)
  }

  return response.json() as Promise<T>
}

export const apiBase = API_BASE
