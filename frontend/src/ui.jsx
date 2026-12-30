import { Component, useEffect, useState } from 'react'

/* ---------- inline SVG icons (stroke, 24 viewBox) ---------- */
const P = {
  grid: <path d="M4 4h7v7H4zM13 4h7v7h-7zM4 13h7v7H4zM13 13h7v7h-7z" />,
  chat: <path d="M4 5h16v11H9l-5 4z" />,
  spark: <path d="M12 3l1.8 5.2L19 10l-5.2 1.8L12 17l-1.8-5.2L5 10l5.2-1.8z M19 16l.9 2.1L22 19l-2.1.9L19 22l-.9-2.1L16 19l2.1-.9z" />,
  checkCircle: <path d="M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18z M8.5 12.5l2.5 2.5 4.5-5.5" />,
  fees: <path d="M3 7h18v11H3z M3 11h18 M7 15h4" />,
  calendar: <path d="M4 6h16v14H4z M4 10h16 M8 3v4 M16 3v4" />,
  book: <path d="M5 4h11a3 3 0 0 1 3 3v13H8a3 3 0 0 1-3-3z M5 17a3 3 0 0 1 3-3h11" />,
  award: <path d="M12 15a6 6 0 1 0 0-12 6 6 0 0 0 0 12z M8.5 14L7 21l5-2.6L17 21l-1.5-7" />,
  library: <path d="M5 4v16 M9 4v16 M13 5l4-1 3.5 15-4 1z M3 20h18" />,
  home: <path d="M4 11l8-7 8 7 M6 9.5V20h12V9.5 M10 20v-5h4v5" />,
  bell: <path d="M6 16v-5a6 6 0 0 1 12 0v5l1.5 3h-15z M10 21a2.2 2.2 0 0 0 4 0" />,
  ticket: <path d="M4 8h16v3a2.5 2.5 0 0 0 0 5v3H4v-3a2.5 2.5 0 0 0 0-5z M13 8v2 M13 14v2" />,
  user: <path d="M12 11a3.5 3.5 0 1 0 0-7 3.5 3.5 0 0 0 0 7z M5 20c.8-3.4 3.6-5 7-5s6.2 1.6 7 5" />,
  users: <path d="M9 11a3.5 3.5 0 1 0 0-7 3.5 3.5 0 0 0 0 7z M3 20c.6-3.2 3-5 6-5s5.4 1.8 6 5 M16 4.6a3.5 3.5 0 0 1 0 6.8 M18.5 15.4c1.4.7 2.3 2.2 2.6 4.6" />,
  salary: <path d="M12 3v18 M16 6.5c-.8-1-2.2-1.5-4-1.5-2.4 0-4 1.2-4 3 0 4.4 8 2.6 8 6 0 1.8-1.7 3-4 3-1.9 0-3.4-.7-4.2-1.8" />,
  doc: <path d="M7 3h7l4 4v14H7z M14 3v4h4 M10 12h5M10 16h5" />,
  eval: <path d="M5 20V10M12 20V4M19 20v-8" />,
  logout: <path d="M9 4H5v16h4 M15 8l4 4-4 4 M19 12H9" />,
  send: <path d="M4 12h15 M13 6l6 6-6 6" />,
  check: <path d="M5 12.5l4.5 4.5L19 7.5" />,
  x: <path d="M6 6l12 12M18 6L6 18" />,
  clock: <path d="M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18z M12 7v5l3.5 2" />,
  shield: <path d="M12 3l7 3v6c0 4.4-3 7.4-7 9-4-1.6-7-4.6-7-9V6z M9.5 12l2 2 3.5-4" />,
  search: <path d="M11 19a8 8 0 1 0 0-16 8 8 0 0 0 0 16z M16.5 16.5L21 21" />,
  eye: <path d="M2.5 12S6 5.5 12 5.5 21.5 12 21.5 12 18 18.5 12 18.5 2.5 12 2.5 12z M12 15a3 3 0 1 0 0-6 3 3 0 0 0 0 6z" />,
  eyeOff: <path d="M4 4l16 16 M9.9 6.2A9.6 9.6 0 0 1 12 6c6 0 9.5 6 9.5 6a17 17 0 0 1-3 3.6 M6.1 8A16.4 16.4 0 0 0 2.5 12S6 18 12 18c1.2 0 2.3-.3 3.3-.7" />,
  mail: <path d="M3 6h18v12H3z M3.5 7l8.5 6 8.5-6" />,
  lock: <path d="M6 11h12v10H6z M9 11V8a3 3 0 0 1 6 0v3 M12 15.5v2" />,
  menu: <path d="M4 7h16M4 12h16M4 17h16" />,
  pin: <path d="M12 21s-6.5-5.4-6.5-10.5a6.5 6.5 0 0 1 13 0C18.5 15.6 12 21 12 21z M12 13a2.6 2.6 0 1 0 0-5.2 2.6 2.6 0 0 0 0 5.2z" />,
  bus: <path d="M4 5h16v11H4z M4 11h16 M7 20v-4 M17 20v-4 M7.5 13.5h.01 M16.5 13.5h.01" />,
  arrow: <path d="M5 12h14 M14 6l6 6-6 6" />,
  plus: <path d="M12 5v14M5 12h14" />,
  download: <path d="M12 4v11 M7 11l5 5 5-5 M5 20h14" />,
}
export const Icon = ({ name, size = 18 }) => (
  <svg width={size} height={size} viewBox="0 0 24 24" fill="none"
       stroke="currentColor" strokeWidth="1.7" strokeLinecap="round"
       strokeLinejoin="round" aria-hidden="true">{P[name] || P.grid}</svg>
)

export const Logo = ({ className = 'logo-plate' }) => (
  <span className={className}>
    <img src="/aurora-logo.png" alt="Aurora University — Temple of Learning" />
  </span>
)

export class ErrorBoundary extends Component {
  state = { failed: false }
  static getDerivedStateFromError() { return { failed: true } }
  render() {
    if (!this.state.failed) return this.props.children
    return (
      <section className="panel">
        <h3>Something went wrong on this page</h3>
        <p className="empty">Reload the page to continue. If it keeps
          happening, sign out and sign in again.</p>
        <button className="btn-primary" onClick={() => location.reload()}>
          Reload page</button>
      </section>
    )
  }
}

export function useLoad(fn, deps) {
  const [data, setData] = useState(null)
  const [err, setErr] = useState('')
  const [tick, setTick] = useState(0)
  useEffect(() => {
    let live = true; setErr('')
    fn().then(d => live && setData(d)).catch(e => live && setErr(e.message))
    return () => { live = false }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [...deps, tick])
  return { data, err, reload: () => setTick(t => t + 1) }
}

export const Loading = () => (
  <div className="state-note"><span className="spinner" />Loading…</div>
)
export const ErrorNote = ({ err }) => <div className="error panel-error">{err}</div>
export const Empty = ({ children }) => <p className="empty">{children}</p>

export const StatusPill = ({ status }) => {
  const s = String(status || '').toLowerCase()
  const cls = ['paid', 'approved', 'eligible', 'closed', 'returned', 'resident']
      .includes(s) ? 'ok'
    : ['pending', 'open', 'issued', 'in progress'].includes(s) ? 'warn'
    : ['rejected', 'overdue'].includes(s) ? 'bad' : 'neutral'
  return <span className={`pill ${cls}`}>{status}</span>
}

export const Stat = ({ label, value, tone, sub, icon }) => (
  <div className="stat">
    {icon && <span className="stat-icon"><Icon name={icon} size={17} /></span>}
    <span className="stat-label">{label}</span>
    <strong className={tone || ''}>{value}</strong>
    {sub && <span className="stat-sub">{sub}</span>}
  </div>
)

export function Ring({ pct, label = 'overall' }) {
  const r = 52, c = 2 * Math.PI * r
  const frac = Math.max(0, Math.min(100, pct)) / 100
  return (
    <svg className="ring" viewBox="0 0 128 128" role="img"
         aria-label={`${label} ${pct}%`}>
      <circle cx="64" cy="64" r={r} className="ring-track" />
      <circle cx="64" cy="64" r={r} className={pct < 75 ? 'ring-val low' : 'ring-val'}
              strokeDasharray={`${c * frac} ${c}`} transform="rotate(-90 64 64)" />
      <text x="64" y="62" className="ring-num">{pct}%</text>
      <text x="64" y="80" className="ring-label">{label}</text>
    </svg>
  )
}

export const Bar = ({ pct, tone }) => (
  <span className="bar"><span
    className={`bar-fill ${tone || (pct < 75 ? 'low' : '')}`}
    style={{ width: `${Math.max(0, Math.min(100, pct))}%` }} /></span>
)

export const Ledger = ({ rows }) => (
  <div className="ledger">
    {rows.map(([k, v, strong]) => (
      <div key={k} className={strong ? 'ledger-row strong' : 'ledger-row'}>
        <span>{k}</span><b>{v}</b>
      </div>
    ))}
  </div>
)

export const PanelHead = ({ title, sub, children }) => (
  <div className="panel-head">
    <div>
      <h3>{title}</h3>
      {sub && <p className="panel-sub">{sub}</p>}
    </div>
    {children}
  </div>
)
