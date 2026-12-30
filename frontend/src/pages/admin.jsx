import { useEffect, useRef, useState } from 'react'
import { api, apiUpload, rs, fmtDate, fmtMonth, greeting } from '../api.js'
import { Icon, useLoad, Loading, ErrorNote, Empty, StatusPill, Stat,
         Bar, Ledger, PanelHead } from '../ui.jsx'
import { NoticeList } from './student.jsx'

export function AdminDashboard({ token, user, go, openAssistant }) {
  const { data, err } = useLoad(async () => {
    const [dash, stats, overview] = await Promise.all([
      api('/api/dashboard', {}, token), api('/api/admin/stats', {}, token),
      api('/api/admin/overview', {}, token)])
    return { dash, stats, overview }
  }, [token])
  if (err) return <ErrorNote err={err} />
  if (!data) return <Loading />
  const { dash, stats, overview } = data
  const s = dash.stats
  const maxIntent = Math.max(1, ...Object.values(stats.queries_by_intent))
  return (
    <div className="page">
      <section className="hero-card">
        <div>
          <div className="kicker light">{greeting()}</div>
          <h2>Registrar office</h2>
          <p>Aurora University · Administration · {dash.today}</p>
          <div className="hero-actions">
            <button className="btn-white" onClick={openAssistant}>
              <Icon name="spark" size={16} /> Ask Aurora Assistant</button>
            <button className="btn-outline-light" onClick={() => go('notices')}>
              <Icon name="bell" size={16} /> Post a notice</button>
          </div>
        </div>
        <div className="hero-stats">
          <div><strong>{s.students}</strong><span>Students</span></div>
          <div><strong>{rs(s.fees_outstanding)}</strong><span>Fees outstanding</span></div>
          <div><strong>{s.open_tickets}</strong><span>Open tickets</span></div>
        </div>
      </section>

      <div className="stat-strip six">
        <Stat icon="users" label="Users" value={s.users} />
        <Stat icon="user" label="Students" value={s.students} />
        <Stat icon="fees" label="Fees collected" value={rs(s.fees_collected)} tone="good" />
        <Stat icon="fees" label="Fees outstanding" value={rs(s.fees_outstanding)}
              tone={s.fees_outstanding ? 'bad' : ''} />
        <Stat icon="salary" label="Payroll pending" value={rs(s.payroll_pending)}
              tone={s.payroll_pending ? 'bad' : ''} />
        <Stat icon="ticket" label="Open tickets" value={s.open_tickets} />
      </div>

      <div className="two-col wide-left">
        <section className="panel">
          <PanelHead title="Students">
            <button className="link-btn small" onClick={() => go('students')}>
              All students <Icon name="arrow" size={13} /></button>
          </PanelHead>
          <StudentsTable students={overview.students} />
          <div className="quick-grid">
            {[['students', 'users', 'Students'], ['fees', 'fees', 'Fees'],
              ['salaries', 'salary', 'Salaries'], ['notices', 'bell', 'Notices'],
              ['requests', 'ticket', 'Requests'], ['knowledge', 'doc', 'Documents'],
              ['eval', 'eval', 'Quality check'], ['profile', 'user', 'Profile']]
              .map(([page, icon, label]) => (
                <button key={page} className="quick-btn" onClick={() => go(page)}>
                  <Icon name={icon} size={19} /><span>{label}</span>
                </button>
              ))}
          </div>
        </section>

        <section className="panel">
          <PanelHead title="Assistant activity" />
          <Ledger rows={[
            ['Total questions', stats.total_queries],
            ['Saved answers reused', stats.cache_hits],
            ['Average response time', `${stats.avg_latency_ms} ms`],
            ['Official documents', stats.kb_documents ?? '—'],
            ['Leave applications', stats.leave_applications],
          ]} />
          <div className="intent-list">
            <div className="rail-head">Questions by topic</div>
            {Object.keys(stats.queries_by_intent).length === 0
              ? <Empty>No questions yet. Ask Aurora something.</Empty>
              : Object.entries(stats.queries_by_intent)
                  .sort((a, b) => b[1] - a[1]).map(([k, v]) => (
                  <div key={k} className="intent-row">
                    <span>{k.replaceAll('_', ' ')}</span>
                    <span className="bar"><span className="bar-fill accent"
                          style={{ width: `${100 * v / maxIntent}%` }} /></span>
                    <b>{v}</b>
                  </div>))}
          </div>
        </section>
      </div>

      <div className="two-col">
        <section className="panel">
          <PanelHead title="Latest notices">
            <button className="link-btn small" onClick={() => go('notices')}>
              Manage notices <Icon name="arrow" size={13} /></button>
          </PanelHead>
          <NoticeList notices={dash.notices} go={go} limit={3} />
        </section>
        <section className="panel">
          <PanelHead title="Recent assistant activity" />
          {stats.recent_logs.length === 0
            ? <Empty>No activity logged yet.</Empty>
            : <div className="table-scroll"><table className="data-table">
                <thead><tr><th>Question</th><th>Topic</th>
                  <th className="num">Response time</th></tr></thead>
                <tbody>{stats.recent_logs.slice(0, 6).map(l => (
                  <tr key={l.id}>
                    <td><div className="log-query">{l.query}</div>
                      <div className="dim small">{l.email || ''}
                        {l.cache_hit ? ' · saved answer' : ''}</div></td>
                    <td className="small">{l.intent.replaceAll('_', ' ')}</td>
                    <td className="num">{l.latency_ms} ms</td></tr>))}
                </tbody></table></div>}
        </section>
      </div>
    </div>
  )
}

function StudentsTable({ students }) {
  if (!students.length) return <Empty>No students registered yet.</Empty>
  return (
    <div className="table-scroll"><table className="data-table">
      <thead><tr><th>Student</th><th>Roll</th><th className="num">Attendance</th>
        <th className="num">Fee balance</th><th>Fees</th></tr></thead>
      <tbody>{students.map(s => (
        <tr key={s.roll_number}>
          <td><b>{s.name}</b><div className="dim small">{s.email}</div></td>
          <td className="mono">{s.roll_number}</td>
          <td className={`num ${s.attendance_percentage < 75 ? 'bad' : ''}`}>
            {s.attendance_percentage}%</td>
          <td className="num">{rs(s.fee_balance)}</td>
          <td><StatusPill status={s.fee_status} /></td></tr>))}
      </tbody></table></div>
  )
}

export function AdminStudents({ token }) {
  const { data, err } = useLoad(() => api('/api/admin/overview', {}, token), [token])
  const [q, setQ] = useState('')
  const [role, setRole] = useState('all')
  if (err) return <ErrorNote err={err} />
  if (!data) return <Loading />
  const students = data.students.filter(s =>
    `${s.name} ${s.email} ${s.roll_number}`.toLowerCase().includes(q.toLowerCase()))
  const users = data.users.filter(u =>
    (role === 'all' || u.role === role) &&
    `${u.name} ${u.email}`.toLowerCase().includes(q.toLowerCase()))
  return (
    <div className="page">
      <div className="stat-strip">
        <Stat icon="users" label="Total users" value={data.users.length} />
        <Stat icon="user" label="Students" value={data.students.length} />
        <Stat icon="checkCircle" label="Below 75% attendance"
              value={data.students.filter(s => s.attendance_percentage < 75).length}
              tone="bad" />
        <Stat icon="fees" label="With fee balance"
              value={data.students.filter(s => s.fee_balance > 0).length} />
      </div>
      <div className="filter-row">
        <span className="search-box">
          <Icon name="search" size={16} />
          <input value={q} placeholder="Search by name, email or roll number…"
                 onChange={e => setQ(e.target.value)} />
        </span>
        {['all', 'student', 'faculty', 'admin'].map(r => (
          <button key={r} className={role === r ? 'chip active' : 'chip'}
                  onClick={() => setRole(r)}>
            {r === 'all' ? 'All roles' : r[0].toUpperCase() + r.slice(1)}</button>
        ))}
      </div>
      <section className="panel">
        <PanelHead title="Students" sub="Attendance and fee position at a glance" />
        <StudentsTable students={students} />
      </section>
      <section className="panel">
        <PanelHead title="Users & roles" />
        {users.length === 0
          ? <Empty>No users match your search.</Empty>
          : <div className="table-scroll"><table className="data-table">
              <thead><tr><th>Name</th><th>Email</th><th>Role</th><th>Department</th></tr></thead>
              <tbody>{users.map(u => (
                <tr key={u.id}><td><b>{u.name}</b></td>
                  <td className="mono small">{u.email}</td>
                  <td><span className="pill neutral">{u.role}</span></td>
                  <td>{u.department || '—'}</td></tr>))}
              </tbody></table></div>}
      </section>
    </div>
  )
}

export function AdminFees({ token }) {
  const { data, err, reload } = useLoad(() => api('/api/admin/fees', {}, token), [token])
  const [amounts, setAmounts] = useState({})
  const [msg, setMsg] = useState('')
  const [msgErr, setMsgErr] = useState(false)
  const [busyId, setBusyId] = useState(null)
  if (err) return <ErrorNote err={err} />
  if (!data) return <Loading />
  const collect = async (s) => {
    const amount = Number(amounts[s.student_id] ?? s.balance)
    if (!amount || amount <= 0) { setMsgErr(true); setMsg('Enter an amount to collect.'); return }
    if (amount > s.balance) {
      setMsgErr(true)
      setMsg(`Amount is more than the pending balance (${rs(s.balance)}).`); return
    }
    setBusyId(s.student_id); setMsg(''); setMsgErr(false)
    try {
      const r = await api(`/api/admin/fees/${s.student_id}/collect`,
        { method: 'POST', body: JSON.stringify({ amount }) }, token)
      setMsg(`${r.message} from ${s.name}. New balance: ${rs(r.fee.balance)}.`)
      setAmounts(a => { const next = { ...a }; delete next[s.student_id]; return next })
      reload()
    } catch (e) { setMsgErr(true); setMsg(e.message) } finally { setBusyId(null) }
  }
  return (
    <div className="page">
      <div className="stat-strip">
        <Stat icon="fees" label="Total fees" value={rs(data.total_amount)} />
        <Stat icon="checkCircle" label="Collected" value={rs(data.collected)} tone="good" />
        <Stat icon="clock" label="Outstanding" value={rs(data.outstanding)}
              tone={data.outstanding ? 'bad' : ''} />
        <Stat icon="users" label="Students with balance" value={data.pending_count} />
      </div>
      <section className="panel">
        <PanelHead title="Student fee records"
                   sub="Collect a payment to update the student’s balance instantly" />
        {msg && <div className={msgErr ? 'error' : 'notice'}
                     style={{ marginBottom: 16 }}>{msg}</div>}
        {data.students.length === 0
          ? <Empty>No student fee records yet.</Empty>
          : <div className="table-scroll"><table className="data-table">
              <thead><tr><th>Student</th><th>Roll</th><th className="num">Total</th>
                <th className="num">Paid</th><th className="num">Balance</th><th>Due</th>
                <th>Status</th><th style={{ width: 230 }}>Collect payment</th></tr></thead>
              <tbody>{data.students.map(s => (
                <tr key={s.student_id}>
                  <td><b>{s.name}</b></td><td className="mono">{s.roll_number}</td>
                  <td className="num">{rs(s.total_amount)}</td>
                  <td className="num">{rs(s.paid_amount)}</td>
                  <td className={`num ${s.balance > 0 ? 'bad' : 'good'}`}>
                    <b>{rs(s.balance)}</b></td>
                  <td>{fmtDate(s.due_date)}</td>
                  <td><StatusPill status={s.status} /></td>
                  <td>{s.balance > 0 ? (
                    <div className="collect-row">
                      <input type="number" min="1" max={s.balance}
                             value={amounts[s.student_id] ?? s.balance}
                             onChange={e => setAmounts(
                               { ...amounts, [s.student_id]: e.target.value })} />
                      <button className="btn-primary small"
                              disabled={busyId === s.student_id}
                              onClick={() => collect(s)}>Collect</button>
                    </div>) : <span className="dim small">Fully paid</span>}
                  </td></tr>))}
              </tbody></table></div>}
      </section>
    </div>
  )
}

export function AdminSalaries({ token }) {
  const [month, setMonth] = useState('')
  const { data, err, reload } = useLoad(
    () => api(`/api/admin/salaries${month ? `?month=${month}` : ''}`, {}, token),
    [token, month])
  const [msg, setMsg] = useState('')
  const [msgErr, setMsgErr] = useState(false)
  const [busyId, setBusyId] = useState(null)
  if (err) return <ErrorNote err={err} />
  if (!data) return <Loading />
  const pay = async (s) => {
    setBusyId(s.id); setMsg(''); setMsgErr(false)
    try {
      const r = await api(`/api/admin/salaries/${s.id}/pay`, { method: 'POST' }, token)
      setMsg(r.message + '.'); reload()
    } catch (e) { setMsgErr(true); setMsg(e.message) } finally { setBusyId(null) }
  }
  return (
    <div className="page">
      <div className="stat-strip">
        <Stat icon="salary" label={`Total net payroll (${fmtMonth(data.month)})`}
              value={rs(data.total_net)} />
        <Stat icon="checkCircle" label="Paid" value={rs(data.paid_net)} tone="good" />
        <Stat icon="clock" label="Pending" value={rs(data.pending_net)}
              tone={data.pending_net ? 'bad' : ''} />
        <Stat icon="users" label="Employees pending" value={data.pending_count} />
      </div>
      <section className="panel">
        <PanelHead title="Faculty & staff salaries">
          <label className="month-select">Month
            <select value={month || data.month} onChange={e => setMonth(e.target.value)}>
              {data.months.map(m => <option key={m} value={m}>{fmtMonth(m)}</option>)}
            </select></label>
        </PanelHead>
        {msg && <div className={msgErr ? 'error' : 'notice'}
                     style={{ marginBottom: 16 }}>{msg}</div>}
        {data.employees.length === 0
          ? <Empty>No salary records for {fmtMonth(data.month)}.</Empty>
          : <div className="table-scroll"><table className="data-table">
              <thead><tr><th>Employee</th><th>Designation</th>
                <th className="num">Basic</th><th className="num">Allowances</th>
                <th className="num">Deductions</th><th className="num">Net</th>
                <th>Status</th><th></th></tr></thead>
              <tbody>{data.employees.map(s => (
                <tr key={s.id}>
                  <td><b>{s.employee_name}</b>
                    <div className="dim small">{s.department}</div></td>
                  <td>{s.designation}</td>
                  <td className="num">{rs(s.basic)}</td>
                  <td className="num">{rs(s.allowances)}</td>
                  <td className="num">− {rs(s.deductions)}</td>
                  <td className="num"><b>{rs(s.net)}</b></td>
                  <td><StatusPill status={s.status} />
                    {s.paid_on && <div className="dim small">paid {fmtDate(s.paid_on)}</div>}</td>
                  <td className="num">{s.status !== 'Paid' && (
                    <button className="btn-primary small" disabled={busyId === s.id}
                            onClick={() => pay(s)}>Mark paid</button>)}</td>
                </tr>))}
              </tbody></table></div>}
      </section>
    </div>
  )
}

export function AdminNotices({ token }) {
  const { data, err, reload } = useLoad(() => api('/api/notices', {}, token), [token])
  const [form, setForm] = useState(
    { title: '', body: '', category: 'General', audience: 'all', pinned: false })
  const [msg, setMsg] = useState('')
  const [msgErr, setMsgErr] = useState(false)
  const [busy, setBusy] = useState(false)
  if (err) return <ErrorNote err={err} />
  if (!data) return <Loading />
  const post = async (e) => {
    e.preventDefault(); setBusy(true); setMsg(''); setMsgErr(false)
    try {
      await api('/api/admin/notices',
        { method: 'POST', body: JSON.stringify(form) }, token)
      setMsg('Notice posted. It is now visible on the portal and in notifications.')
      setForm({ title: '', body: '', category: 'General', audience: 'all', pinned: false })
      reload()
    } catch (e2) { setMsgErr(true); setMsg(e2.message) } finally { setBusy(false) }
  }
  const remove = async (n) => {
    setMsg(''); setMsgErr(false)
    try {
      await api(`/api/admin/notices/${n.id}`, { method: 'DELETE' }, token)
      setMsg(`Notice “${n.title}” removed.`); reload()
    } catch (e) { setMsgErr(true); setMsg(e.message) }
  }
  return (
    <div className="page">
      <div className="two-col wide-left">
        <section className="panel">
          <PanelHead title="Published notices"
                     sub="Shown on dashboards, the Notices page and notifications" />
          {msg && <div className={msgErr ? 'error' : 'notice'}
                       style={{ marginBottom: 16 }}>{msg}</div>}
          {data.length === 0
            ? <Empty>No notices published yet.</Empty>
            : <div className="notice-list">
                {data.map(n => (
                  <article key={n.id} className={n.pinned ? 'notice-item pinned' : 'notice-item'}>
                    <div className="notice-meta">
                      <span className="pill neutral">{n.category}</span>
                      <span className="pill neutral">For: {n.audience}</span>
                      {n.pinned ? <span className="pill warn">Important</span> : null}
                      <span className="dim small">{fmtDate(n.created_at)}</span>
                      <button className="link-btn small danger-link"
                              onClick={() => remove(n)}>Remove</button>
                    </div>
                    <h4>{n.title}</h4><p>{n.body}</p>
                  </article>
                ))}
              </div>}
        </section>
        <section className="panel">
          <PanelHead title="Post a notice" />
          <form className="form" onSubmit={post}>
            <label>Title
              <input required value={form.title}
                     placeholder="e.g. Holiday on 26 January"
                     onChange={e => setForm({ ...form, title: e.target.value })} />
            </label>
            <label>Category
              <select value={form.category}
                      onChange={e => setForm({ ...form, category: e.target.value })}>
                {['General', 'Examinations', 'Fees', 'Academics', 'Scholarships',
                  'Placements', 'Library', 'Transport', 'Holiday']
                  .map(c => <option key={c}>{c}</option>)}
              </select>
            </label>
            <label>Visible to
              <select value={form.audience}
                      onChange={e => setForm({ ...form, audience: e.target.value })}>
                <option value="all">Everyone</option>
                <option value="student">Students</option>
                <option value="faculty">Faculty</option>
                <option value="admin">Admin only</option>
              </select>
            </label>
            <label>Message
              <textarea required rows={5} value={form.body}
                        placeholder="Write the announcement…"
                        onChange={e => setForm({ ...form, body: e.target.value })} />
            </label>
            <label className="check-label">
              <input type="checkbox" checked={form.pinned}
                     onChange={e => setForm({ ...form, pinned: e.target.checked })} />
              Mark as important (shown first)
            </label>
            <button className="btn-primary wide" disabled={busy}>
              {busy ? 'Posting…' : 'Post notice'}</button>
          </form>
        </section>
      </div>
    </div>
  )
}

export function AdminRequests({ token }) {
  const { data, err, reload } = useLoad(
    () => api('/api/admin/overview', {}, token), [token])
  const [msg, setMsg] = useState('')
  const [msgErr, setMsgErr] = useState(false)
  const [busyId, setBusyId] = useState(null)
  if (err) return <ErrorNote err={err} />
  if (!data) return <Loading />
  const act = async (fn, done) => {
    setMsg(''); setMsgErr(false)
    try { await fn(); setMsg(done); reload() }
    catch (e) { setMsgErr(true); setMsg(e.message) } finally { setBusyId(null) }
  }
  const decideLeave = (l, status) => {
    setBusyId(`leave-${l.id}`)
    act(() => api(`/api/leave/${l.id}/status`,
      { method: 'POST', body: JSON.stringify({ status }) }, token),
      `${l.student_name}’s leave ${status.toLowerCase()}.`)
  }
  const setTicket = (t, status) => {
    setBusyId(`ticket-${t.id}`)
    act(() => api(`/api/tickets/${t.id}/status`,
      { method: 'POST', body: JSON.stringify({ status }) }, token),
      `Ticket #${t.id} marked ${status.toLowerCase()}.`)
  }
  return (
    <div className="page">
      <div className="stat-strip">
        <Stat icon="calendar" label="Pending leave"
              value={data.leave_applications.filter(l => l.status === 'Pending').length} />
        <Stat icon="ticket" label="Open tickets"
              value={data.tickets.filter(t => t.status === 'Open').length} />
        <Stat icon="clock" label="In progress"
              value={data.tickets.filter(t => t.status === 'In progress').length} />
        <Stat icon="checkCircle" label="Closed tickets"
              value={data.tickets.filter(t => t.status === 'Closed').length} />
      </div>
      {msg && <div className={msgErr ? 'error' : 'notice'}>{msg}</div>}
      <section className="panel">
        <PanelHead title="Leave applications" />
        {data.leave_applications.length === 0
          ? <Empty>No leave applications yet.</Empty>
          : <div className="table-scroll"><table className="data-table">
              <thead><tr><th>Student</th><th>Dates</th><th>Reason</th>
                <th>Status</th><th></th></tr></thead>
              <tbody>{data.leave_applications.map(l => (
                <tr key={l.id}><td><b>{l.student_name}</b>{' '}
                    <span className="mono dim">{l.roll_number}</span></td>
                  <td>{fmtDate(l.from_date)} → {fmtDate(l.to_date)}</td>
                  <td>{l.reason}</td><td><StatusPill status={l.status} /></td>
                  <td className="num">{l.status === 'Pending' && (
                    <span className="btn-pair">
                      <button className="btn-primary small"
                              disabled={busyId === `leave-${l.id}`}
                              onClick={() => decideLeave(l, 'Approved')}>Approve</button>
                      <button className="btn-ghost small"
                              disabled={busyId === `leave-${l.id}`}
                              onClick={() => decideLeave(l, 'Rejected')}>Reject</button>
                    </span>)}</td></tr>))}
              </tbody></table></div>}
      </section>
      <section className="panel">
        <PanelHead title="Support tickets" />
        {data.tickets.length === 0
          ? <Empty>No support tickets yet.</Empty>
          : <div className="table-scroll"><table className="data-table">
              <thead><tr><th>#</th><th>Subject</th><th>Raised by</th>
                <th>Status</th><th></th></tr></thead>
              <tbody>{data.tickets.map(t => (
                <tr key={t.id}><td className="mono">{t.id}</td>
                  <td><b>{t.subject}</b><div className="dim small">{t.category}</div></td>
                  <td>{t.user_name} <span className="dim small">({t.user_role})</span></td>
                  <td><StatusPill status={t.status} /></td>
                  <td className="num">
                    <span className="btn-pair">
                      {t.status === 'Open' && (
                        <button className="btn-ghost small"
                                disabled={busyId === `ticket-${t.id}`}
                                onClick={() => setTicket(t, 'In progress')}>
                          Start work</button>)}
                      {t.status !== 'Closed' && (
                        <button className="btn-primary small"
                                disabled={busyId === `ticket-${t.id}`}
                                onClick={() => setTicket(t, 'Closed')}>Close</button>)}
                    </span></td></tr>))}
              </tbody></table></div>}
      </section>
    </div>
  )
}

export function AdminEval({ token }) {
  const [ev, setEv] = useState(null)
  const [err, setErr] = useState('')
  const [busy, setBusy] = useState(false)
  const run = async () => {
    setBusy(true); setErr('')
    try { setEv(await api('/api/admin/eval', {}, token)) }
    catch (e) { setErr(e.message) } finally { setBusy(false) }
  }
  useEffect(() => { run() }, [])
  return (
    <div className="page">
      <section className="panel">
        <PanelHead title="Assistant quality check"
                   sub="Answer accuracy · source use · refusing unsupported questions">
          <button className="btn-primary" onClick={run} disabled={busy}>
            {busy ? 'Checking…' : 'Run checks'}</button>
        </PanelHead>
        {err && <div className="error">{err}</div>}
        {!ev && !err && <Loading />}
        {ev && <>
          <div className="stat-strip eval-stats">
            {Object.entries(ev.metrics).map(([k, v]) => (
              <Stat key={k} label={({ planning_accuracy: 'Planning accuracy',
                evidence_extraction: 'Source accuracy',
                grounded_accuracy: 'Document-based accuracy',
                noise_robustness: 'Tricky-question handling',
                task_completion: 'Task completion', overall_pass: 'Overall pass',
                avg_response_time: 'Average response time',
                total_cases: 'Total checks' })[k.replace(/_(%|ms)$/, '')]
                || k.replaceAll('_', ' ').replace(' %', '')}
                    value={k.endsWith('_%') ? `${v}%`
                      : k.endsWith('_ms') ? `${v} ms` : v} />))}
          </div>
          <div className="table-scroll"><table className="data-table">
            <thead><tr><th>Result</th><th>Check</th><th>Test question</th><th>Answer type</th></tr></thead>
            <tbody>{ev.results.map((r, i) => (
              <tr key={i}>
                <td>{r.passed
                  ? <span className="pill ok"><Icon name="check" size={12} /> Pass</span>
                  : <span className="pill warn"><Icon name="x" size={12} /> Fail</span>}</td>
                <td className="small">{{ planning: 'Step-by-step answers',
                  evidence: 'Finding the right document',
                  grounded: 'Answering only from documents',
                  noise: 'Tricky questions',
                  task: 'Completing requests' }[r.capability] || r.capability}</td>
                <td>{r.query}</td>
                <td className="small">{r.actual_intent.replaceAll('_', ' ')}</td>
              </tr>))}
            </tbody></table></div>
        </>}
      </section>
    </div>
  )
}

export function KnowledgePage({ token, user }) {
  const { data: docs, err, reload } = useLoad(
    () => api('/api/knowledge', {}, token), [token])
  const [form, setForm] = useState({ title: '', content: '' })
  const [msg, setMsg] = useState('')
  const [msgErr, setMsgErr] = useState(false)
  const [busy, setBusy] = useState(false)
  const [q, setQ] = useState('')
  const fileRef = useRef(null)
  const add = async (e) => {
    e.preventDefault(); setBusy(true); setMsg(''); setMsgErr(false)
    try {
      const r = await api('/api/knowledge',
        { method: 'POST', body: JSON.stringify(form) }, token)
      setMsg(`${r.message}. Aurora can use it in the next answer.`)
      setForm({ title: '', content: '' }); reload()
    } catch (e2) { setMsgErr(true); setMsg(e2.message) } finally { setBusy(false) }
  }
  const upload = async (e) => {
    const file = e.target.files?.[0]
    if (!file) return
    setBusy(true); setMsg(''); setMsgErr(false)
    try {
      const r = await apiUpload('/api/knowledge/upload', file, token)
      setMsg(`${r.message}. Aurora can use it in the next answer.`)
      reload()
    } catch (e2) { setMsgErr(true); setMsg(e2.message) }
    finally { setBusy(false); e.target.value = '' }
  }
  const list = (docs || []).filter(d =>
    `${d.title} ${d.preview}`.toLowerCase().includes(q.toLowerCase()))
  return (
    <div className="page">
      <p className="page-intro">
        These official documents are what Aurora searches before answering a
        policy question.{docs && <> There are currently{' '}
        <b>{docs.length} official documents</b>.</>}</p>
      <div className="filter-row">
        <span className="search-box">
          <Icon name="search" size={16} />
          <input value={q} placeholder="Search documents…"
                 onChange={e => setQ(e.target.value)} />
        </span>
      </div>
      {err && <ErrorNote err={err} />}
      {!docs && !err && <Loading />}
      {docs && list.length === 0 && (
        <section className="panel">
          <Empty>{q ? 'No documents match your search.' : 'No documents yet.'}</Empty>
        </section>)}
      {list.length > 0 && (
        <section className="panel no-pad">
          <div className="doc-index">
            {list.map((d, i) => (
              <article key={`${d.title}-${i}`} className="doc-row">
                <span className="doc-num">{String(i + 1).padStart(2, '0')}</span>
                <div className="doc-main">
                  <h3>{d.title}</h3>
                  <p>{d.preview}{d.preview.length >= 300 ? '…' : ''}</p>
                </div>
              </article>
            ))}
          </div>
        </section>
      )}
      {user.role === 'admin' && (
        <section className="panel">
          <PanelHead title="Add a document"
                     sub="Available immediately — Aurora can use it in the next answer" />
          {msg && <div className={msgErr ? 'error' : 'notice'}
                       style={{ marginBottom: 16 }}>{msg}</div>}
          <form className="form two-col-form" onSubmit={add}>
            <label>Title
              <input required value={form.title} placeholder="e.g. Scholarship Policy"
                     onChange={e => setForm({ ...form, title: e.target.value })} />
            </label>
            <label>Upload a .txt or .md file instead
              <input ref={fileRef} type="file" accept=".txt,.md" onChange={upload} />
            </label>
            <label className="span-2">Document text
              <textarea required rows={6} value={form.content}
                        placeholder="Paste the official document text here…"
                        onChange={e => setForm({ ...form, content: e.target.value })} />
            </label>
            <div className="span-2">
              <button className="btn-primary" disabled={busy}>
                {busy ? 'Adding…' : 'Add document'}</button>
            </div>
          </form>
        </section>
      )}
    </div>
  )
}
