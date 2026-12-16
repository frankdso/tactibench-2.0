// Talks to `python -m tactibench serve` through the dev server's /api proxy.

export const API_HINT = 'Saving needs the API running: python -m tactibench serve'

export type Reply<T> = { ok: true; data: T } | { ok: false; message: string }

async function call<T>(path: string, init?: RequestInit): Promise<Reply<T>> {
  let response: Response
  try {
    response = await fetch(path, init)
  } catch {
    return { ok: false, message: API_HINT }
  }
  const text = await response.text()
  let data: unknown
  try {
    data = JSON.parse(text)
  } catch {
    return { ok: false, message: API_HINT }
  }
  if ((data as { offline?: boolean })?.offline) return { ok: false, message: API_HINT }
  if (!response.ok) {
    const error = (data as { error?: string })?.error
    return { ok: false, message: error ?? `${response.status} from the API` }
  }
  return { ok: true, data: data as T }
}

export const get = <T>(path: string) => call<T>(path)

export const post = <T>(path: string, body: unknown) =>
  call<T>(path, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) })

const NAME_KEY = 'tactibench.reviewer'
export const savedName = () => localStorage.getItem(NAME_KEY) ?? ''
export const saveName = (name: string) => localStorage.setItem(NAME_KEY, name)
