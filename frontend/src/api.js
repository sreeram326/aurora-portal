// Deployed builds set VITE_API_URL to the backend URL (with or without a
// trailing /api — both work). Local dev leaves it unset and the Vite proxy
// forwards /api to localhost:8000.
const API_BASE = (() => {
  const raw = (import.meta.env.VITE_API_URL || '').trim().replace(/\/+$/, '')
  if (!raw) return ''
  return raw.endsWith('/api') ? raw : `${raw}/api`
})()
const apiUrl = (path) =>
  API_BASE ? API_BASE + path.replace(/^\/api/, '') : path
export const BACKEND_DOWN = API_BASE
  ? 'Aurora is waking up — wait about a minute and try again.'
  : 'Aurora is not running yet. Start it in the other terminal ' +
    '(python -m uvicorn app.main:app --port 8000), then try again.'

export const api = async (path, opts = {}, token) => {
  let res
  try {
    res = await fetch(apiUrl(path), {
      headers: { 'Content-Type': 'application/json',
                 ...(token ? { Authorization: `Bearer ${token}` } : {}) },
      ...opts,
    })
  } catch {
    const e = new Error(BACKEND_DOWN); e.offline = true; throw e
  }
  const data = await res.json().catch(() => ({}))
  if (!res.ok) {
    // A proxy 5xx with no JSON detail means the backend on :8000 is down.
    if (!data.detail && res.status >= 500) {
      const e = new Error(BACKEND_DOWN); e.offline = true; throw e
    }
    const e = new Error(data.detail || 'Request failed'); e.status = res.status; throw e
  }
  return data
}

export const apiUpload = async (path, file, token) => {
  const form = new FormData()
  form.append('file', file)
  let res
  try {
    res = await fetch(apiUrl(path), {
      method: 'POST', body: form,
      headers: { Authorization: `Bearer ${token}` },
    })
  } catch {
    throw new Error(BACKEND_DOWN)
  }
  const data = await res.json().catch(() => ({}))
  if (!res.ok) {
    if (!data.detail && res.status >= 500) throw new Error(BACKEND_DOWN)
    const e = new Error(data.detail || 'Upload failed'); e.status = res.status; throw e
  }
  return data
}

export const rs = (n) =>
  n == null ? '—' : `Rs. ${Number(n).toLocaleString('en-IN')}`

export const fmtDate = (iso) => {
  if (!iso) return '—'
  const d = new Date(`${String(iso).slice(0, 10)}T00:00:00`)
  return Number.isNaN(d) ? iso : d.toLocaleDateString('en-IN',
    { day: 'numeric', month: 'short', year: 'numeric' })
}
export const fmtDateTime = (iso) => {
  if (!iso) return '—'
  const d = new Date(String(iso).replace(' ', 'T'))
  return Number.isNaN(d) ? fmtDate(iso) : d.toLocaleString('en-IN',
    { day: 'numeric', month: 'short', year: 'numeric',
      hour: 'numeric', minute: '2-digit' })
}
export const fmtMonth = (ym) => {
  if (!ym) return '—'
  const d = new Date(`${ym}-01T00:00:00`)
  return Number.isNaN(d) ? ym : d.toLocaleDateString('en-IN',
    { month: 'long', year: 'numeric' })
}
export const fmtTime = (hhmm) => {
  if (!hhmm) return ''
  const [h, m] = hhmm.split(':').map(Number)
  const suffix = h >= 12 ? 'PM' : 'AM'
  const hour = h % 12 === 0 ? 12 : h % 12
  return `${hour}:${String(m).padStart(2, '0')} ${suffix}`
}
export const initials = (name = '') => name.replace(/^Dr\.\s*/, '')
  .split(' ').filter(Boolean).slice(0, 2).map(w => w[0]).join('').toUpperCase()
export const firstName = (name = '') =>
  name.replace(/^Dr\.\s*/, '').split(' ')[0]
export const greeting = () => {
  const h = new Date().getHours()
  return h < 12 ? 'Good morning' : h < 17 ? 'Good afternoon' : 'Good evening'
}
