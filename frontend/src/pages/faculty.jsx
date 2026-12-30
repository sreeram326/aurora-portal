import { useState } from 'react'
import { api, rs, fmtDate, fmtMonth, fmtTime, greeting } from '../api.js'
import { Icon, useLoad, Loading, ErrorNote, Empty, StatusPill, Stat,
         Bar, Ledger, PanelHead } from '../ui.jsx'
import { NoticeList } from './student.jsx'

export function FacultyDashboard({ token, user, go, openAssistant }) {
  const { data, err } = useLoad(() => api('/api/dashboard', {}, token), [token])
  if (err) return <ErrorNote err={err} />
  if (!data) return <Loading />
  const sal = data.salary?.latest
  return (
    <div className="page">
      <section className="hero-card">
        <div>
          <div className="kicker light">{greeting()}</div>
          <h2>{user.name}</h2>
          <p>{user.department} · Class advisor, Semester 4 Section A</p>
          <div className="hero-actions">
            <button className="btn-white" onClick={openAssistant}>
              <Icon name="spark" size={16} /> Ask Aurora Assistant</button>
            <button className="btn-outline-light" onClick={() => go('class')}>
              <Icon name="users" size={16} /> My class</button>
          </div>
        </div>
        <div className="hero-stats">
          <div><strong>{data.class.students}</strong><span>Advisees</span></div>
          <div><strong>{data.class.average}%</strong><span>Average attendance</span></div>
          <div><strong>{data.pending_leave}</strong><span>Leave to review</span></div>
        </div>
      </section>
      <div className="stat-strip">
        <Stat icon="users" label="Advisees" value={data.class.students} />
        <Stat icon="checkCircle" label="Below 75% attendance" value={data.class.below_75}
              tone={data.class.below_75 ? 'bad' : 'good'} />
        <Stat icon="calendar" label="Leave awaiting decision" value={data.pending_leave}
              tone={data.pending_leave ? 'bad' : ''} />
        <Stat icon="salary" label="Latest salary"
              value={sal ? rs(sal.net) : '—'}
              sub={sal ? `${fmtMonth(sal.month)} · ${sal.status}` : ''} />
      </div>
      <div className="two-col wide-left">
        <section className="panel">
          <PanelHead title={`Today’s classes — ${data.today}`}>
            <button className="link-btn small" onClick={() => go('timetable')}>
              Full timetable <Icon name="arrow" size={13} /></button>
          </PanelHead>
          {data.timetable_today.length === 0
            ? <Empty>No classes scheduled for you today.</Empty>
            : <div className="today-list">
                {data.timetable_today.map(s => (
                  <div key={s.id} className="today-row">
                    <span className="today-time">{fmtTime(s.start_time)}</span>
                    <div><b>{s.subject}</b>
                      <div className="dim small">Section A · {s.room} · {s.kind}</div></div>
                    <span className="dim small">{fmtTime(s.end_time)}</span>
                  </div>
                ))}
              </div>}
          <div className="quick-grid">
            {[['class', 'users', 'My class'], ['timetable', 'calendar', 'Timetable'],
              ['courses', 'book', 'My courses'], ['salary', 'salary', 'Salary'],
              ['notices', 'bell', 'Notices'], ['tickets', 'ticket', 'Tickets'],
              ['knowledge', 'doc', 'Documents'], ['profile', 'user', 'Profile']]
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

export function FacultyClass({ token }) {
  const { data, err, reload } = useLoad(
    () => api('/api/faculty/class-summary', {}, token), [token])
  const [msg, setMsg] = useState('')
  const [msgErr, setMsgErr] = useState(false)
  const [busyId, setBusyId] = useState(null)
  if (err) return <ErrorNote err={err} />
  if (!data) return <Loading />
  const below = data.students.filter(s => s.below_75)
  const avg = data.students.length
    ? (data.students.reduce((n, s) => n + s.attendance_percentage, 0)
       / data.students.length).toFixed(1) : '—'
  const decide = async (leave, status) => {
    setBusyId(leave.id); setMsg(''); setMsgErr(false)
    try {
      const r = await api(`/api/leave/${leave.id}/status`,
        { method: 'POST', body: JSON.stringify({ status }) }, token)
      setMsg(`${leave.student_name}’s leave ${r.message.split(' ')[1]}.`); reload()
    } catch (e) { setMsgErr(true); setMsg(e.message) } finally { setBusyId(null) }
  }
  return (
    <div className="page">
      <div className="stat-strip">
        <Stat icon="users" label="Advisees" value={data.students.length} />
        <Stat icon="checkCircle" label="Average attendance" value={`${avg}%`} />
        <Stat icon="clock" label="Below 75%" value={below.length}
              tone={below.length ? 'bad' : ''} />
        <Stat icon="calendar" label="Pending leave"
              value={data.leave_applications.filter(l => l.status === 'Pending').length} />
      </div>
      {msg && <div className={msgErr ? 'error' : 'notice'}>{msg}</div>}
      <section className="panel">
        <PanelHead title="Class attendance"
                   sub="CSE (AI & ML) · Semester 4 · Section A" />
        {data.students.length === 0
          ? <Empty>No advisees assigned to your account yet.</Empty>
          : <div className="table-scroll"><table className="data-table">
              <thead><tr><th>Student</th><th>Roll</th>
                <th className="num">Attendance</th><th style={{ width: '30%' }}></th>
                <th>Status</th></tr></thead>
              <tbody>{data.students.map(s => (
                <tr key={s.roll_number}><td><b>{s.name}</b></td>
                  <td className="mono">{s.roll_number}</td>
                  <td className={`num ${s.below_75 ? 'bad' : ''}`}>
                    {s.attendance_percentage}%</td>
                  <td><Bar pct={s.attendance_percentage} /></td>
                  <td>{s.below_75 ? <span className="pill warn">Below 75%</span>
                                  : <span className="pill ok">Eligible</span>}</td></tr>))}
              </tbody></table></div>}
      </section>
      <section className="panel">
        <PanelHead title="Leave applications"
                   sub="Approve or reject applications from your class" />
        {data.leave_applications.length === 0
          ? <Empty>No leave applications yet.</Empty>
          : <div className="table-scroll"><table className="data-table">
              <thead><tr><th>Student</th><th>Dates</th><th>Reason</th>
                <th>Status</th><th></th></tr></thead>
              <tbody>{data.leave_applications.map(l => (
                <tr key={l.id}>
                  <td><b>{l.student_name}</b>{' '}
                    <span className="mono dim">{l.roll_number}</span></td>
                  <td>{fmtDate(l.from_date)} → {fmtDate(l.to_date)}</td>
                  <td>{l.reason}</td>
                  <td><StatusPill status={l.status} /></td>
                  <td className="num">{l.status === 'Pending' && (
                    <span className="btn-pair">
                      <button className="btn-primary small"
                              disabled={busyId === l.id}
                              onClick={() => decide(l, 'Approved')}>Approve</button>
                      <button className="btn-ghost small"
                              disabled={busyId === l.id}
                              onClick={() => decide(l, 'Rejected')}>Reject</button>
                    </span>)}</td></tr>))}
              </tbody></table></div>}
      </section>
    </div>
  )
}

export function MySalary({ token }) {
  const { data, err } = useLoad(() => api('/api/my/salary', {}, token), [token])
  if (err) return <ErrorNote err={err} />
  if (!data) return <Loading />
  const l = data.latest
  if (!l) return (
    <section className="panel"><PanelHead title="My salary" />
      <Empty>No salary record found for your account.</Empty></section>)
  return (
    <div className="page">
      <div className="two-col">
        <section className="panel">
          <PanelHead title={`Payslip — ${fmtMonth(l.month)}`}>
            <StatusPill status={l.status} /></PanelHead>
          <div className="fee-balance">
            <span>Net salary</span><strong>{rs(l.net)}</strong></div>
          <Ledger rows={[
            ['Employee', l.employee_name], ['Designation', l.designation],
            ['Department', l.department], ['Basic', rs(l.basic)],
            ['Allowances', rs(l.allowances)],
            ['Deductions', `− ${rs(l.deductions)}`],
            ['Paid on', l.paid_on ? fmtDate(l.paid_on) : 'Not yet paid'],
          ]} />
        </section>
        <section className="panel">
          <PanelHead title="Salary history" />
          <div className="table-scroll"><table className="data-table">
            <thead><tr><th>Month</th><th className="num">Basic</th>
              <th className="num">Allowances</th><th className="num">Deductions</th>
              <th className="num">Net</th><th>Status</th></tr></thead>
            <tbody>{data.history.map(s => (
              <tr key={s.id}><td>{fmtMonth(s.month)}</td>
                <td className="num">{rs(s.basic)}</td>
                <td className="num">{rs(s.allowances)}</td>
                <td className="num">− {rs(s.deductions)}</td>
                <td className="num"><b>{rs(s.net)}</b></td>
                <td><StatusPill status={s.status} /></td></tr>))}
            </tbody></table></div>
        </section>
      </div>
    </div>
  )
}
