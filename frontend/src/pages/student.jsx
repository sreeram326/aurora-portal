import { useState } from 'react'
import { api, rs, fmtDate, fmtDateTime, fmtTime, greeting, firstName } from '../api.js'
import { Icon, useLoad, Loading, ErrorNote, Empty, StatusPill, Stat,
         Ring, Bar, Ledger, PanelHead } from '../ui.jsx'

const DAYS = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday']

// Defensive: an old backend/database may still return 10-scale values.
// The college maximum is 4.0, so rescale anything above it for display.
const OLD_SCALE = [[10, 4.0], [9, 3.7], [8, 3.3], [7, 3.0], [6, 2.7], [5, 2.3], [4, 2.0]]
export function gpa4(v) {
  if (v == null) return v
  if (v <= 4) return v
  for (let i = 0; i < OLD_SCALE.length - 1; i++) {
    const [hi, hiV] = OLD_SCALE[i], [lo, loV] = OLD_SCALE[i + 1]
    if (v <= hi && v >= lo) return loV + (hiV - loV) * (v - lo) / (hi - lo)
  }
  return 4.0
}
const GRADE4 = { 'A+': 4.0, A: 3.7, 'A-': 3.3, 'B+': 3.3, B: 3.0, 'B-': 2.7, 'C+': 2.7, C: 2.3, 'C-': 2.0, D: 1.0, F: 0 }
export function points4(r) {
  return r.grade_points > 4 ? (GRADE4[r.grade] ?? gpa4(r.grade_points)) : r.grade_points
}

export function NoticeList({ notices, go, limit }) {
  const list = limit ? notices.slice(0, limit) : notices
  if (!list.length) return <Empty>No notices right now.</Empty>
  return (
    <div className="notice-list">
      {list.map(n => (
        <article key={n.id} className={n.pinned ? 'notice-item pinned' : 'notice-item'}>
          <div className="notice-meta">
            <span className="pill neutral">{n.category}</span>
            {n.pinned ? <span className="pill warn">Important</span> : null}
            <span className="dim small">{fmtDate(n.created_at)}</span>
          </div>
          <h4>{n.title}</h4>
          <p>{n.body}</p>
          <div className="dim small">Posted by {n.posted_by}</div>
        </article>
      ))}
      {limit && notices.length > limit && (
        <button className="link-btn small" onClick={() => go('notices')}>
          View all notices <Icon name="arrow" size={13} /></button>
      )}
    </div>
  )
}

export function NoticesPage({ token }) {
  const { data, err } = useLoad(() => api('/api/notices', {}, token), [token])
  const [filter, setFilter] = useState('All')
  if (err) return <ErrorNote err={err} />
  if (!data) return <Loading />
  const cats = ['All', ...new Set(data.map(n => n.category))]
  const list = filter === 'All' ? data : data.filter(n => n.category === filter)
  return (
    <div className="page">
      <div className="filter-row">
        {cats.map(c => (
          <button key={c} className={filter === c ? 'chip active' : 'chip'}
                  onClick={() => setFilter(c)}>{c}</button>
        ))}
      </div>
      <section className="panel">
        <PanelHead title="University notices"
                   sub="Announcements from the Registrar office and departments" />
        <NoticeList notices={list} />
      </section>
    </div>
  )
}

function TimetableTable({ entries, today, showFaculty = true }) {
  if (!entries.length) return <Empty>No classes scheduled.</Empty>
  return (
    <div className="tt-grid">
      {DAYS.map(day => {
        const slots = entries.filter(e => e.day === day)
        if (!slots.length) return null
        return (
          <section key={day} className={day === today ? 'tt-day today' : 'tt-day'}>
            <header>
              <span>{day}</span>
              {day === today && <span className="pill ok">Today</span>}
            </header>
            {slots.map(s => (
              <div key={s.id} className={`tt-slot kind-${s.kind.toLowerCase().replace(' ', '-')}`}>
                <div className="tt-time">{fmtTime(s.start_time)} – {fmtTime(s.end_time)}</div>
                <div className="tt-subject">{s.subject}</div>
                <div className="tt-meta">
                  {showFaculty && s.faculty_name !== '—' && <span>{s.faculty_name}</span>}
                  <span>{s.room}</span><span>{s.kind}</span>
                </div>
              </div>
            ))}
          </section>
        )
      })}
    </div>
  )
}

export function TimetablePage({ token, user }) {
  const { data, err } = useLoad(() => api('/api/my/timetable', {}, token), [token])
  if (err) return <ErrorNote err={err} />
  if (!data) return <Loading />
  const todaySlots = data.entries.filter(e => e.day === data.today)
  return (
    <div className="page">
      <section className="panel">
        <PanelHead title={user.role === 'faculty' ? 'My teaching timetable' : 'Class timetable'}
                   sub={user.role === 'faculty'
                     ? 'Your scheduled classes for CSE (AI & ML), Semester 4, Section A'
                     : 'CSE (AI & ML) · Semester 4 · Section A · Room C-204'} />
        {data.entries.length === 0
          ? <Empty>No classes are assigned to your account yet. Once the
              department allots your subjects, your weekly timetable will
              appear here.</Empty>
          : todaySlots.length === 0
          ? <Empty>No classes today ({data.today}). Enjoy the break.</Empty>
          : <p className="page-intro" style={{ marginBottom: 14 }}>
              Today ({data.today}) you have <b>{todaySlots.length} sessions</b>,
              starting {fmtTime(todaySlots[0].start_time)} with {todaySlots[0].subject}.</p>}
        <TimetableTable entries={data.entries} today={data.today}
                        showFaculty={user.role !== 'faculty'} />
      </section>
    </div>
  )
}

export function StudentDashboard({ token, user, go, openAssistant }) {
  const { data, err } = useLoad(() => api('/api/dashboard', {}, token), [token])
  if (err) return <ErrorNote err={err} />
  if (!data) return <Loading />
  const a = data.attendance, f = data.fees
  const eligible = a.overall_percentage >= 75
  return (
    <div className="page">
      <section className="hero-card">
        <div>
          <div className="kicker light">{greeting()}</div>
          <h2>{user.name}</h2>
          <p>{data.student?.department} · Semester {data.student?.semester}
             {' '}· Section {data.student?.section}
             {' '}· Roll <span className="mono">{data.student?.roll_number}</span></p>
          <div className="hero-actions">
            <button className="btn-white" onClick={openAssistant}>
              <Icon name="spark" size={16} /> Ask Aurora Assistant</button>
            <button className="btn-outline-light" onClick={() => go('timetable')}>
              <Icon name="calendar" size={16} /> Today’s timetable</button>
          </div>
        </div>
        <div className="hero-ring">
          {a.subjects.length ? <>
            <Ring pct={a.overall_percentage} label="attendance" />
            <span className={eligible ? 'pill ok' : 'pill warn'}>
              {eligible ? 'Eligible for exams' : 'Below 75% requirement'}</span>
          </> : <>
            <div className="hero-welcome-mark"><Icon name="spark" size={30} /></div>
            <span className="pill neutral">Attendance will appear here</span>
          </>}
        </div>
      </section>

      <div className="stat-strip">
        <Stat icon="checkCircle" label="Attendance"
              value={a.subjects.length ? `${a.overall_percentage}%` : '—'}
              tone={a.subjects.length ? (eligible ? 'good' : 'bad') : ''}
              sub={!a.subjects.length ? 'No classes recorded yet'
                : eligible ? 'Eligible for examinations' : 'Condonation range 65–75%'} />
        <Stat icon="fees" label="Fee balance" value={rs(f.balance)}
              tone={f.balance > 0 ? 'bad' : 'good'}
              sub={f.balance > 0 ? `Due ${fmtDate(f.due_date)}` : 'Fully paid'} />
        <Stat icon="award" label="Credits" value={data.results.total_credits || '—'}
              sub={data.results.total_credits
                ? `Overall grade point average ${gpa4(data.results.overall_gpa ?? data.results.cgpa).toFixed(2)} out of 4.0`
                : 'Results will appear after examinations'} />
        <Stat icon="library" label="Library books" value={data.library.length}
              sub={data.library.length
                ? `Next due ${fmtDate(data.library[0].due_on)}` : 'None issued'} />
      </div>

      <div className="two-col wide-left">
        <section className="panel">
          <PanelHead title={`Today’s classes — ${data.today}`}>
            <button className="link-btn small" onClick={() => go('timetable')}>
              Full timetable <Icon name="arrow" size={13} /></button>
          </PanelHead>
          {data.timetable_today.length === 0
            ? <Empty>No classes today. A good day to visit the library.</Empty>
            : <div className="today-list">
                {data.timetable_today.map(s => (
                  <div key={s.id} className="today-row">
                    <span className="today-time">{fmtTime(s.start_time)}</span>
                    <div>
                      <b>{s.subject}</b>
                      <div className="dim small">{s.faculty_name} · {s.room} · {s.kind}</div>
                    </div>
                    <span className="dim small">{fmtTime(s.end_time)}</span>
                  </div>
                ))}
              </div>}
          <div className="quick-grid">
            {[['attendance', 'checkCircle', 'Attendance'], ['fees', 'fees', 'Pay fees'],
              ['results', 'award', 'Results'], ['library', 'library', 'Library'],
              ['leave', 'calendar', 'Apply leave'], ['tickets', 'ticket', 'Raise ticket'],
              ['timetable', 'calendar', 'Timetable'], ['transport', 'bus', 'Transport']]
              .map(([page, icon, label]) => (
                <button key={page} className="quick-btn" onClick={() => go(page)}>
                  <Icon name={icon} size={19} /><span>{label}</span>
                </button>
              ))}
          </div>
        </section>

        <section className="panel">
          <PanelHead title="Notices">
            <button className="link-btn small" onClick={() => go('notices')}>
              View all <Icon name="arrow" size={13} /></button>
          </PanelHead>
          <NoticeList notices={data.notices} go={go} limit={3} />
        </section>
      </div>
    </div>
  )
}

export function AttendancePage({ token, go }) {
  const { data, err } = useLoad(async () => {
    const [attendance, profile] = await Promise.all([
      api('/api/my/attendance', {}, token), api('/api/my/profile', {}, token)])
    return { attendance, profile }
  }, [token])
  if (err) return <ErrorNote err={err} />
  if (!data) return <Loading />
  const a = data.attendance
  const eligible = a.overall_percentage >= 75
  const total = a.subjects.reduce((n, s) => n + s.total_classes, 0)
  const attended = a.subjects.reduce((n, s) => n + s.attended_classes, 0)
  return (
    <div className="page">
      <div className="stat-strip">
        <Stat icon="checkCircle" label="Overall attendance"
              value={a.subjects.length ? `${a.overall_percentage}%` : '—'}
              tone={a.subjects.length ? (eligible ? 'good' : 'bad') : ''}
              sub={a.subjects.length ? '' : 'No classes recorded yet'} />
        <Stat icon="calendar" label="Classes attended" value={`${attended} / ${total}`} />
        <Stat icon="award" label="Exam eligibility"
              value={!a.subjects.length ? '—' : eligible ? 'Eligible' : 'Not yet'}
              tone={a.subjects.length ? (eligible ? 'good' : 'bad') : ''}
              sub="Minimum 75% required" />
        <Stat icon="doc" label="Subjects" value={a.subjects.length} />
      </div>
      <section className="panel">
        <PanelHead title="Subject-wise attendance"
                   sub="Semester 4 · CSE (AI & ML) · Section A" />
        {a.subjects.length === 0
          ? <Empty>No attendance has been recorded for your account yet. Once your classes begin and attendance is marked, subject-wise percentages will appear here.</Empty>
          : <div className="attendance-flex">
              <Ring pct={a.overall_percentage} />
              <div className="subject-list">
                {a.subjects.map(s => (
                  <div key={s.subject} className="subject-row">
                    <div className="subject-top">
                      <span>{s.subject}</span>
                      <b className={s.percentage < 75 ? 'bad' : ''}>{s.percentage}%</b>
                    </div>
                    <div className="subject-bar-row">
                      <Bar pct={s.percentage} />
                      <span className="mono dim">
                        {s.attended_classes}/{s.total_classes} classes</span>
                    </div>
                  </div>
                ))}
                <p className="fineprint">
                  {eligible
                    ? 'You meet the minimum 75% requirement for semester examinations.'
                    : a.overall_percentage >= 65
                    ? 'Between 65% and 75% you may apply for condonation with a medical certificate, subject to the Principal’s approval.'
                    : 'Below 65% condonation does not apply as per the attendance policy.'}
                </p>
                <button className="link-btn small" onClick={() => go('assistant')}>
                  Ask Aurora about my eligibility <Icon name="arrow" size={13} /></button>
              </div>
            </div>}
      </section>
    </div>
  )
}

export function FeesPage({ token }) {
  const { data, err, reload } = useLoad(async () => {
    const [fees, payments] = await Promise.all([
      api('/api/my/fees', {}, token), api('/api/my/fee-payments', {}, token)])
    return { fees, payments }
  }, [token])
  const [amount, setAmount] = useState('')
  const [method, setMethod] = useState('UPI')
  const [msg, setMsg] = useState('')
  const [msgErr, setMsgErr] = useState(false)
  const [busy, setBusy] = useState(false)
  const [receipt, setReceipt] = useState(null)
  if (err) return <ErrorNote err={err} />
  if (!data) return <Loading />
  const f = data.fees
  const pay = async (e) => {
    e.preventDefault()
    const value = Number(amount || f.balance)
    if (!value || value <= 0) { setMsgErr(true); setMsg('Enter an amount to pay.'); return }
    if (value > f.balance) {
      setMsgErr(true)
      setMsg(`Amount is more than your pending balance (${rs(f.balance)}).`); return
    }
    setBusy(true); setMsg(''); setMsgErr(false)
    try {
      const r = await api('/api/my/fees/pay',
        { method: 'POST', body: JSON.stringify({ amount: value, method }) }, token)
      setReceipt(r.payment)
      setMsg(`Payment successful. Receipt ${r.payment.receipt_no}. ` +
             `New balance: ${rs(r.fee.balance)}.`)
      setAmount(''); reload()
    } catch (e2) { setMsgErr(true); setMsg(e2.message) } finally { setBusy(false) }
  }
  return (
    <div className="page">
      <div className="two-col">
        <section className="panel">
          <PanelHead title="Semester fee">
            {f.total_amount != null && <StatusPill status={f.status} />}
          </PanelHead>
          {f.total_amount == null
            ? <Empty>No fee record found for this account.</Empty>
            : <>
                <div className="fee-balance">
                  <span>Balance due</span>
                  <strong className={f.balance > 0 ? 'bad' : 'good'}>{rs(f.balance)}</strong>
                </div>
                <Ledger rows={[
                  ['Semester', f.semester], ['Total fee', rs(f.total_amount)],
                  ['Paid so far', rs(f.paid_amount)], ['Due date', fmtDate(f.due_date)],
                ]} />
                <div className="subject-bar-row" style={{ marginTop: 14 }}>
                  <Bar pct={f.total_amount ? 100 * f.paid_amount / f.total_amount : 100}
                       tone="accent" />
                  <span className="mono dim">
                    {f.total_amount ? Math.round(100 * f.paid_amount / f.total_amount) : 100}% paid</span>
                </div>
              </>}
        </section>

        <section className="panel">
          <PanelHead title="Pay fee online"
                     sub="UPI, card or net banking — receipt is generated instantly" />
          {msg && <div className={msgErr ? 'error' : 'notice'}
                       style={{ marginBottom: 14 }}>{msg}</div>}
          {f.balance > 0 ? (
            <form className="form" onSubmit={pay}>
              <label>Amount (Rs.)
                <input type="number" min="1" max={f.balance}
                       value={amount} placeholder={String(f.balance)}
                       onChange={e => setAmount(e.target.value)} />
              </label>
              <label>Payment method
                <select value={method} onChange={e => setMethod(e.target.value)}>
                  <option>UPI</option><option>Card</option><option>Net banking</option>
                </select>
              </label>
              <button className="btn-primary wide" disabled={busy}>
                {busy ? 'Processing…' : `Pay ${rs(Number(amount || f.balance))}`}
              </button>
              <p className="fineprint">
                You can pay the full balance or an instalment. Students facing
                financial difficulty may pay in two instalments with approval.</p>
            </form>
          ) : <Empty>Your semester fee is fully paid. Nothing is due.</Empty>}
          {receipt && (
            <div className="receipt">
              <div className="receipt-head">
                <Icon name="checkCircle" size={18} /> Payment receipt</div>
              <Ledger rows={[
                ['Receipt number', receipt.receipt_no],
                ['Amount', rs(receipt.amount), true],
                ['Method', receipt.method],
                ['Reference', receipt.reference],
                ['Paid on', fmtDateTime(receipt.paid_on)],
              ]} />
            </div>
          )}
        </section>
      </div>

      <section className="panel">
        <PanelHead title="Payment history" sub="Receipts for every instalment paid" />
        {data.payments.length === 0
          ? <Empty>No payments recorded yet.</Empty>
          : <div className="table-scroll"><table className="data-table">
              <thead><tr><th>Receipt</th><th>Date</th><th>Method</th>
                <th>Reference</th><th className="num">Amount</th></tr></thead>
              <tbody>{data.payments.map(p => (
                <tr key={p.id}><td className="mono">{p.receipt_no}</td>
                  <td>{fmtDateTime(p.paid_on)}</td><td>{p.method}</td>
                  <td className="mono small">{p.reference}</td>
                  <td className="num"><b>{rs(p.amount)}</b></td></tr>))}
              </tbody></table></div>}
      </section>
    </div>
  )
}

export function CoursesPage({ token, user }) {
  const { data, err } = useLoad(() => api('/api/my/courses', {}, token), [token])
  if (err) return <ErrorNote err={err} />
  if (!data) return <Loading />
  const credits = data.reduce((n, c) => n + c.credits, 0)
  return (
    <div className="page">
      <div className="stat-strip">
        <Stat icon="book" label={user.role === 'faculty' ? 'Courses taught' : 'Enrolled courses'}
              value={data.length} />
        <Stat icon="award" label="Total credits" value={credits} />
        <Stat icon="users" label="Department" value="CSE (AI & ML)" />
        <Stat icon="calendar" label="Semester" value="4 · Section A" />
      </div>
      <div className="card-grid">
        {data.map(c => (
          <article key={c.id} className="course-card">
            <div className="course-top">
              <span className="course-code mono">{c.code}</span>
              <span className="pill neutral">{c.credits} credits</span>
            </div>
            <h3>{c.name}</h3>
            <div className="course-meta">
              <span><Icon name="user" size={14} /> {c.faculty_name}</span>
              <span><Icon name="pin" size={14} /> {c.room}</span>
            </div>
            {c.attendance_percentage != null && (
              <div className="subject-bar-row">
                <Bar pct={c.attendance_percentage} />
                <span className="mono dim">{c.attendance_percentage}% attendance</span>
              </div>
            )}
          </article>
        ))}
      </div>
      {data.length === 0 && (
        <section className="panel"><Empty>
          {user.role === 'faculty'
            ? 'No courses are allotted to your account yet. Once the department assigns your subjects, they will appear here with credits and rooms.'
            : 'No courses found for this account yet. Enrolled subjects will appear here.'}
        </Empty></section>)}
    </div>
  )
}

export function ResultsPage({ token }) {
  const { data, err } = useLoad(() => api('/api/my/results', {}, token), [token])
  const [sem, setSem] = useState(null)
  if (err) return <ErrorNote err={err} />
  if (!data) return <Loading />
  if (!data.semesters.length) return (
    <section className="panel">
      <PanelHead title="Results" />
      <Empty>No results published yet for this account. Semester 4 results
        will appear here after the examinations.</Empty>
    </section>)
  const active = data.semesters.find(s => s.semester === sem)
    || data.semesters[data.semesters.length - 1]
  return (
    <div className="page">
      <div className="stat-strip">
        <Stat icon="book" label="Credits" value={data.total_credits} tone="good"
              sub="Credits completed across published semesters" />
        <Stat icon="award" label="Overall GPA" value={gpa4(data.overall_gpa ?? data.cgpa).toFixed(2)}
              sub="Out of 4.0" />
        <Stat icon="calendar" label="Semesters published" value={data.semesters.length} />
        <Stat icon="eval" label={`Semester ${active.semester} GPA`} value={gpa4(active.sgpa).toFixed(2)}
              sub="Out of 4.0" />
      </div>
      <section className="panel">
        <PanelHead title="Semester results">
          <div className="filter-row" style={{ margin: 0 }}>
            {data.semesters.map(s => (
              <button key={s.semester}
                      className={active.semester === s.semester ? 'chip active' : 'chip'}
                      onClick={() => setSem(s.semester)}>
                Semester {s.semester}</button>
            ))}
          </div>
        </PanelHead>
        <div className="table-scroll"><table className="data-table">
          <thead><tr><th>Subject</th><th className="num">Credits</th>
            <th>Grade</th><th className="num">Grade points (of 4.0)</th></tr></thead>
          <tbody>{active.subjects.map(r => (
            <tr key={r.id}><td><b>{r.subject}</b></td>
              <td className="num">{r.credits}</td>
              <td><span className={`grade grade-${r.grade.replace('+', 'plus')}`}>{r.grade}</span></td>
              <td className="num">{points4(r).toFixed(1)}</td></tr>))}
          </tbody>
          <tfoot><tr><td><b>Semester GPA</b></td><td className="num"><b>{active.credits}</b></td>
            <td></td><td className="num"><b>{gpa4(active.sgpa).toFixed(2)}</b></td></tr></tfoot>
        </table></div>
      </section>
    </div>
  )
}

export function LibraryPage({ token }) {
  const { data, err } = useLoad(() => api('/api/my/library', {}, token), [token])
  if (err) return <ErrorNote err={err} />
  if (!data) return <Loading />
  return (
    <div className="page">
      <div className="stat-strip">
        <Stat icon="library" label="Books issued" value={data.issued}
              sub="Limit: 4 books for 14 days" />
        <Stat icon="clock" label="Overdue" value={data.loans.filter(l => l.overdue).length}
              tone={data.loans.some(l => l.overdue) ? 'bad' : ''} />
        <Stat icon="fees" label="Fine due" value={rs(data.fine_due)}
              tone={data.fine_due ? 'bad' : 'good'} sub="Rs. 2 per day after due date" />
        <Stat icon="calendar" label="Library hours" value="8 AM – 8 PM"
              sub="Working days" />
      </div>
      <section className="panel">
        <PanelHead title="My library books"
                   sub="Renew once from the library desk before the due date" />
        {data.loans.length === 0
          ? <Empty>No books issued right now. Visit the central library to borrow.</Empty>
          : <div className="table-scroll"><table className="data-table">
              <thead><tr><th>Book</th><th>Issued</th><th>Due</th>
                <th>Status</th><th className="num">Fine</th></tr></thead>
              <tbody>{data.loans.map(l => (
                <tr key={l.id}>
                  <td><b>{l.title}</b><div className="dim small">{l.author}</div></td>
                  <td>{fmtDate(l.issued_on)}</td>
                  <td className={l.overdue ? 'bad' : ''}><b>{fmtDate(l.due_on)}</b></td>
                  <td>{l.overdue ? <span className="pill bad">Overdue</span>
                                 : <StatusPill status={l.status} />}</td>
                  <td className="num">{l.fine ? rs(l.fine) : '—'}</td></tr>))}
              </tbody></table></div>}
      </section>
    </div>
  )
}

export function TransportPage({ token, go }) {
  const { data, err } = useLoad(() => api('/api/my/services', {}, token), [token])
  if (err) return <ErrorNote err={err} />
  if (!data) return <Loading />
  const t = data.transport
  return (
    <div className="page">
      {t ? (
        <div className="two-col">
          <section className="panel">
            <PanelHead title="My bus pass">
              <StatusPill status={t.fee_status} /></PanelHead>
            <Ledger rows={[
              ['Route', t.route], ['Pickup point', t.pickup_point, true],
              ['Bus number', t.bus_number],
              ['Pass valid until', fmtDate(t.pass_valid_until)],
            ]} />
          </section>
          <section className="panel">
            <PanelHead title="Bus timings" />
            <ul className="plain-list">
              <li>College buses reach campus by <b>8:40 AM</b>.</li>
              <li>Evening buses leave at <b>4:15 PM</b> from the main gate.</li>
              <li>Carry your bus pass every day; it is checked at boarding.</li>
              <li>Route changes are announced in Notices a day in advance.</li>
            </ul>
            <button className="link-btn small" onClick={() => go('notices')}>
              Check transport notices <Icon name="arrow" size={13} /></button>
          </section>
        </div>
      ) : (
        <section className="panel">
          <PanelHead title="Transport" />
          <Empty>You do not have a college bus pass. Apply at the transport
            office with your identity card and a passport photo.</Empty>
          <button className="btn-primary" onClick={() => go('tickets')}>
            Raise a ticket</button>
        </section>
      )}
    </div>
  )
}

export function LeavePage({ token, openAssistant }) {
  const { data, err, reload } = useLoad(() => api('/api/my/leave', {}, token), [token])
  const today = new Date().toISOString().slice(0, 10)
  const [form, setForm] = useState({ from_date: today, to_date: today, reason: '' })
  const [msg, setMsg] = useState('')
  const [msgErr, setMsgErr] = useState(false)
  const [busy, setBusy] = useState(false)
  if (err) return <ErrorNote err={err} />
  if (!data) return <Loading />
  const submit = async (e) => {
    e.preventDefault(); setBusy(true); setMsg(''); setMsgErr(false)
    try {
      await api('/api/my/leave',
        { method: 'POST', body: JSON.stringify(form) }, token)
      setMsg('Leave application submitted. Your class advisor will review it.')
      setForm({ from_date: today, to_date: today, reason: '' }); reload()
    } catch (e2) { setMsgErr(true); setMsg(e2.message) } finally { setBusy(false) }
  }
  return (
    <div className="page">
      <div className="two-col wide-left">
        <section className="panel">
          <PanelHead title="My leave applications">
            <button className="link-btn small" onClick={openAssistant}>
              Apply through Aurora <Icon name="spark" size={13} /></button>
          </PanelHead>
          {data.length === 0
            ? <Empty>No leave applications yet. Use the form to apply.</Empty>
            : <div className="table-scroll"><table className="data-table">
                <thead><tr><th>#</th><th>Dates</th><th>Reason</th><th>Status</th></tr></thead>
                <tbody>{data.map(l => (
                  <tr key={l.id}><td className="mono">{l.id}</td>
                    <td>{fmtDate(l.from_date)} → {fmtDate(l.to_date)}</td>
                    <td>{l.reason}</td><td><StatusPill status={l.status} /></td></tr>))}
                </tbody></table></div>}
          <p className="fineprint">
            Leave up to three days is approved by the class advisor; longer
            leave needs the Head of Department. Medical leave needs a
            medical certificate.</p>
        </section>
        <section className="panel">
          <PanelHead title="Apply for leave" />
          {msg && <div className={msgErr ? 'error' : 'notice'}
                       style={{ marginBottom: 14 }}>{msg}</div>}
          <form className="form" onSubmit={submit}>
            <label>From date
              <input required type="date" min={today} value={form.from_date}
                     onChange={e => setForm({ ...form, from_date: e.target.value })} />
            </label>
            <label>To date
              <input required type="date" min={form.from_date} value={form.to_date}
                     onChange={e => setForm({ ...form, to_date: e.target.value })} />
            </label>
            <label>Reason
              <textarea required rows={3} value={form.reason}
                        placeholder="e.g. Family function at home"
                        onChange={e => setForm({ ...form, reason: e.target.value })} />
            </label>
            <button className="btn-primary wide" disabled={busy}>
              {busy ? 'Submitting…' : 'Submit application'}</button>
          </form>
        </section>
      </div>
    </div>
  )
}

export function TicketsPage({ token, openAssistant }) {
  const { data, err, reload } = useLoad(() => api('/api/my/tickets', {}, token), [token])
  const [form, setForm] = useState({ category: 'IT / Wifi', subject: '', description: '' })
  const [msg, setMsg] = useState('')
  const [msgErr, setMsgErr] = useState(false)
  const [busy, setBusy] = useState(false)
  if (err) return <ErrorNote err={err} />
  if (!data) return <Loading />
  const submit = async (e) => {
    e.preventDefault(); setBusy(true); setMsg(''); setMsgErr(false)
    try {
      const t = await api('/api/my/tickets',
        { method: 'POST', body: JSON.stringify(form) }, token)
      setMsg(`Ticket #${t.id} raised. The support team will look into it.`)
      setForm({ category: 'IT / Wifi', subject: '', description: '' }); reload()
    } catch (e2) { setMsgErr(true); setMsg(e2.message) } finally { setBusy(false) }
  }
  return (
    <div className="page">
      <div className="two-col wide-left">
        <section className="panel">
          <PanelHead title="My support tickets">
            <button className="link-btn small" onClick={openAssistant}>
              Raise through Aurora <Icon name="spark" size={13} /></button>
          </PanelHead>
          {data.length === 0
            ? <Empty>No tickets yet. Raise one if something is not working.</Empty>
            : <div className="table-scroll"><table className="data-table">
                <thead><tr><th>#</th><th>Subject</th><th>Category</th>
                  <th>Raised</th><th>Status</th></tr></thead>
                <tbody>{data.map(t => (
                  <tr key={t.id}><td className="mono">{t.id}</td>
                    <td><b>{t.subject}</b>
                      {t.description && <div className="dim small">{t.description}</div>}</td>
                    <td>{t.category}</td><td>{fmtDate(t.created_at)}</td>
                    <td><StatusPill status={t.status} /></td></tr>))}
                </tbody></table></div>}
        </section>
        <section className="panel">
          <PanelHead title="Raise a ticket" />
          {msg && <div className={msgErr ? 'error' : 'notice'}
                       style={{ marginBottom: 14 }}>{msg}</div>}
          <form className="form" onSubmit={submit}>
            <label>Category
              <select value={form.category}
                      onChange={e => setForm({ ...form, category: e.target.value })}>
                {['IT / Wifi', 'Library', 'Transport', 'Fees',
                  'Examinations', 'Classroom', 'Other'].map(c =>
                  <option key={c}>{c}</option>)}
              </select>
            </label>
            <label>Subject
              <input required value={form.subject}
                     placeholder="e.g. Wifi is not working in the classroom"
                     onChange={e => setForm({ ...form, subject: e.target.value })} />
            </label>
            <label>Details (optional)
              <textarea rows={3} value={form.description}
                        placeholder="Anything that helps the team fix it faster"
                        onChange={e => setForm({ ...form, description: e.target.value })} />
            </label>
            <button className="btn-primary wide" disabled={busy}>
              {busy ? 'Raising…' : 'Raise ticket'}</button>
          </form>
        </section>
      </div>
    </div>
  )
}

export function ProfilePage({ token, user, onUserUpdate }) {
  const { data, err, reload } = useLoad(() => api('/api/my/profile', {}, token), [token])
  const [form, setForm] = useState(null)
  const [msg, setMsg] = useState('')
  const [msgErr, setMsgErr] = useState(false)
  const [busy, setBusy] = useState(false)
  if (err) return <ErrorNote err={err} />
  if (!data) return <Loading />
  const values = form || { name: data.name, phone: data.phone || '',
                           address: data.address || '' }
  const st = data.student || {}
  const save = async (e) => {
    e.preventDefault(); setBusy(true); setMsg(''); setMsgErr(false)
    try {
      const updated = await api('/api/my/profile',
        { method: 'PATCH', body: JSON.stringify(values) }, token)
      onUserUpdate({ ...user, ...updated })
      setMsg('Profile updated.'); reload()
    } catch (e2) { setMsgErr(true); setMsg(e2.message) } finally { setBusy(false) }
  }
  return (
    <div className="page">
      <section className="record-head panel">
        <div className="profile-id">
          <div className="avatar large">
            {data.name.replace(/^Dr\.\s*/, '').split(' ').slice(0, 2)
              .map(w => w[0]).join('').toUpperCase()}
          </div>
          <div>
            <h2>{data.name}</h2>
            <div className="record-meta">
              <span className="pill neutral">{data.role}</span>
              {data.department && <span>{data.department}</span>}
              {st.roll_number && <span>Roll <b className="mono">{st.roll_number}</b></span>}
              {st.semester && <span>Semester {st.semester} · Section {st.section}</span>}
              {st.advisor && <span>Advisor {st.advisor}</span>}
            </div>
          </div>
        </div>
      </section>
      <div className="two-col">
        <section className="panel">
          <PanelHead title="University record" />
          <Ledger rows={[
            ['Full name', data.name], ['Email', data.email],
            ['Role', data.role], ['Department', data.department || '—'],
            ...(st.roll_number ? [['Roll number', st.roll_number],
              ['Semester', `${st.semester} · Section ${st.section}`],
              ['Class advisor', st.advisor || '—']] : []),
          ]} />
          <p className="fineprint">University record details are maintained by
            the Registrar office. Contact them for corrections.</p>
        </section>
        <section className="panel">
          <PanelHead title="Contact details" sub="Keep these up to date for university communication" />
          {msg && <div className={msgErr ? 'error' : 'notice'}
                       style={{ marginBottom: 14 }}>{msg}</div>}
          <form className="form" onSubmit={save}>
            <label>Full name
              <input required value={values.name}
                     onChange={e => setForm({ ...values, name: e.target.value })} />
            </label>
            <label>Phone
              <input value={values.phone} placeholder="98765 43210"
                     onChange={e => setForm({ ...values, phone: e.target.value })} />
            </label>
            <label>Address
              <textarea rows={2} value={values.address}
                        onChange={e => setForm({ ...values, address: e.target.value })} />
            </label>
            <button className="btn-primary" disabled={busy}>
              {busy ? 'Saving…' : 'Save changes'}</button>
          </form>
        </section>
      </div>
    </div>
  )
}
