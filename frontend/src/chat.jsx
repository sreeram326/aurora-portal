import { useEffect, useRef, useState } from 'react'
import { api, rs, fmtDate, fmtMonth, firstName } from './api.js'
import { Icon, Ledger } from './ui.jsx'

export const SAMPLES = {
  student: [
    'What is my attendance percentage and am I eligible for exams?',
    'What is my attendance percentage?',
    'Am I eligible for exams based on my attendance?',
    'What is my fee balance?',
    'How much fee have I paid so far?',
    'When is my fee due date?',
    'I want to apply for leave tomorrow because of a family function',
    'Please raise a ticket, wifi is not working in the classroom',
    'Please raise a ticket, the library printer is not working',
    'What is the minimum attendance required for examinations?',
    'What is the condonation rule for attendance between 65 and 75 percent?',
    'What is the attendance policy if it falls below 65 percent?',
    'How is attendance percentage calculated as per policy?',
    'Can reference books be issued from the library?',
    'What should I do if I lose my bus pass?',
    'How can I apply for a transfer certificate?',
    'Within how many days are official transcripts issued?',
    'How many books can I borrow from the library and for how long?',
    'What fine is charged for each library book returned after the due date?',
    'What are the library timings on working days?',
    'What is the fee structure for B.Tech programmes?',
    'What is the late fee charged after the due date?',
    'Can students facing financial difficulty pay the semester fee in two instalments as per the fee structure?',
    'According to the fee structure, how can fee receipts be downloaded?',
    'When do the semester end examinations begin?',
    'When are the first internal assessment tests scheduled?',
    'What is the last working day of the even semester?',
    'When do the even semester classes begin?',
    'What must students carry to every examination?',
    'What items are not allowed inside the examination hall?',
    'What is the retest rule if I miss an internal assessment test?',
    'Who approves leave of more than three days?',
    'What certificate is needed for medical leave?',
    'How can I apply for the merit-cum-means scholarship?',
    'Who is eligible for the academic excellence scholarship?',
    'How do I register for campus placement drives?',
    'When are placement training sessions held?',
    'How can students apply for a bus pass at the transport office?',
    'What time do college buses reach and leave the college?',
    'How do I apply for a bonafide certificate?',
    'What should a student do after losing the college identity card?',
    'How do I get a duplicate hall ticket?',
    'Is the college closed on public holidays?',
  ],
  faculty: [
    'Show class attendance summary',
    'Which students are below 75 percent attendance?',
    'Show attendance summary for my advisees',
    'What is my salary?',
    'Show my payslip',
    'When was my salary paid?',
    'Please raise a ticket, projector is not working in my classroom',
    'Please raise a ticket, the classroom fan is not working',
    'What is the minimum attendance required for examinations?',
    'What is the condonation rule for attendance between 65 and 75 percent?',
    'When are the first internal assessment tests scheduled?',
    'When do the semester end examinations begin?',
    'What is the last working day of the even semester?',
    'What is the retest rule if a student misses an internal assessment test?',
    'Who approves leave of more than three days?',
    'What certificate is needed for medical leave?',
    'When are hall tickets issued to students?',
    'How early must students report to the examination hall?',
    'What are the library timings on working days?',
    'What is the last date to apply for the merit-cum-means scholarship?',
    'When does the Training and Placement Cell conduct placement drives?',
    'How can students apply for a bus pass at the transport office?',
    'How do students apply for a bonafide certificate?',
    'What is the fee structure for B.Tech programmes?',
    'What is the late fee charged after the due date?',
  ],
  admin: [
    'Give me the fee summary',
    'How much fee has been collected?',
    'What is the outstanding fee amount?',
    'Give me the salary summary',
    'How many employees have pending salary payments?',
    'What is the total salary payroll this month?',
    'What is my salary?',
    'Show class attendance summary',
    'Show all students attendance',
    'Which students are below 75 percent attendance?',
    'Please raise a ticket, the office printer is not working',
    'What is the minimum attendance required for examinations?',
    'What is the condonation rule for attendance between 65 and 75 percent?',
    'What is the fee structure for B.Tech programmes?',
    'What is the late fee charged after the due date?',
    'Can students facing financial difficulty pay the semester fee in two instalments as per the fee structure?',
    'When do the semester end examinations begin?',
    'When are the second internal assessment tests scheduled?',
    'What is the last working day of the even semester?',
    'Who is eligible for the academic excellence scholarship?',
    'When does the Training and Placement Cell conduct placement drives?',
    'What is the college bus pass fee per academic year?',
    'How do students apply for a bonafide certificate?',
    'What fine is charged for each library book returned after the due date?',
    'What are the library timings on working days?',
  ],
}

const welcomeFor = (user) => {
  const first = firstName(user.name)
  return user.role === 'student'
    ? `${first}, your student record is connected. Ask about your attendance and exam eligibility, fees, leave, or any college policy.`
    : user.role === 'faculty'
    ? `${first}, your faculty account is connected. Ask for the class attendance summary, your salary, or any college policy.`
    : 'Your admin account is connected. Ask for the fee summary, salary summary, class attendance, or any college policy.'
}

/** The Aurora assistant. Full page shows the prompt rail; the floating
 * panel (compact) is available from every portal page. */
export function Assistant({ token, user, compact = false }) {
  const [msgs, setMsgs] = useState([{ from: 'bot', answer: welcomeFor(user) }])
  const [input, setInput] = useState('')
  const [busy, setBusy] = useState(false)
  const bottom = useRef(null)
  useEffect(() => {
    bottom.current?.scrollIntoView({ behavior: 'smooth', block: 'nearest' })
  }, [msgs, busy])

  const send = async (text, retryIdx = null) => {
    const message = (text ?? input).trim()
    if (!message || busy) return
    setInput(''); setBusy(true)
    if (retryIdx === null) {
      setMsgs(m => [...m, { from: 'user', answer: message }])
    } else {
      setMsgs(m => m.filter((_, i) => i !== retryIdx))
    }
    try {
      const resp = await api('/api/chat',
        { method: 'POST', body: JSON.stringify({ message }) }, token)
      setMsgs(m => [...m, { from: 'bot', ...resp }])
    } catch (e) {
      if (e.offline) {
        setMsgs(m => [...m, { from: 'notice', answer: e.message, retry: message }])
      } else {
        setMsgs(m => [...m, { from: 'bot', answer: e.message, error: true }])
      }
    } finally { setBusy(false) }
  }
  const confirm = async (action, idx) => {
    setBusy(true)
    try {
      const resp = await api('/api/chat/confirm',
        { method: 'POST', body: JSON.stringify({ action }) }, token)
      setMsgs(m => [...m.map((x, i) => i === idx ? { ...x, pending_action: null } : x),
                    { from: 'bot', ...resp }])
    } catch (e) {
      if (e.offline) {
        setMsgs(m => [...m, { from: 'notice', answer: e.message }])
      } else {
        setMsgs(m => [...m.map((x, i) => i === idx && /already covers/.test(e.message)
          ? { ...x, pending_action: null } : x),
          { from: 'bot', answer: e.message, error: true }])
      }
    } finally { setBusy(false) }
  }

  const stream = (
    <div className="chat-col">
      <div className="chat-stream">
        {msgs.map((m, i) => m.from === 'user' ? (
          <div key={i} className="msg-user">
            <div className="msg-user-bubble">{m.answer}</div>
          </div>
        ) : m.from === 'notice' ? (
          <div key={i} className="chat-notice" role="status">
            <span>{m.answer}</span>
            {m.retry && (
              <button className="btn-retry" disabled={busy}
                      onClick={() => send(m.retry, i)}>Retry</button>
            )}
          </div>
        ) : (
          <div key={i} className="msg-bot">
            <div className="bot-mark"><Icon name="spark" size={15} /></div>
            <div className="bot-body">
              <div className="bot-head">
                <span className="bot-name">Aurora</span>
                {m.cache_hit && <span className="cache-tag">saved answer</span>}
              </div>
              <p className={m.error ? 'bot-answer error-text' : 'bot-answer'}>{m.answer}</p>
              <ToolResult result={m.tool_result} />
              {m.evidence?.length > 0 && (
                <div className="evidence">
                  <div className="evidence-head">Evidence from college documents</div>
                  {m.evidence.map((e, j) => (
                    <figure key={j} className="ev">
                      <blockquote>{e.text}</blockquote>
                      <figcaption><span className="ev-source">{e.source}</span></figcaption>
                    </figure>
                  ))}
                </div>
              )}
              {m.plan?.length > 0 && (
                <details className="plan">
                  <summary>How Aurora worked this out · {m.plan.length} steps</summary>
                  <ol className="plan-steps">
                    {m.plan.map((p, j) => <li key={j}><span>{j + 1}</span>{p}</li>)}
                  </ol>
                  {m.tools_called?.length > 0 &&
                    <div className="plan-tools">Records checked: {m.tools_called
                      .map(t => t.replaceAll('_', ' ')
                        .replace('knowledge base', 'official documents')
                        .replace(/^get /, 'check ')).join(' · ')}</div>}
                </details>
              )}
              {m.pending_action && (
                <div className="confirm-box">
                  <div>
                    <strong>Confirm leave application</strong>
                    <span>{fmtDate(m.pending_action.from_date)} to {fmtDate(m.pending_action.to_date)} — {m.pending_action.reason}</span>
                  </div>
                  <button className="btn-primary" disabled={busy}
                          onClick={() => confirm(m.pending_action, i)}>
                    <Icon name="check" size={15} /> Confirm &amp; submit
                  </button>
                </div>
              )}
            </div>
          </div>
        ))}
        {busy && (
          <div className="msg-bot">
            <div className="bot-mark"><Icon name="spark" size={15} /></div>
            <div className="bot-body">
              <div className="bot-head"><span className="bot-name">Aurora</span></div>
              <div className="typing"><span /><span /><span /></div>
            </div>
          </div>
        )}
        <div ref={bottom} />
      </div>
      <div className="composer">
        <input value={input} maxLength={2000}
               placeholder="Ask about attendance, fees, leave, policies…"
               onChange={e => setInput(e.target.value)}
               onKeyDown={e => e.key === 'Enter' && send()} />
        <button className="btn-send" onClick={() => send()}
                disabled={busy || !input.trim()} title="Send">
          <Icon name="send" size={17} /></button>
      </div>
      <div className="composer-hint">
        Aurora answers only from your university record and official documents.
      </div>
    </div>
  )

  if (compact) return stream
  return (
    <div className="chat-layout">
      {stream}
      <aside className="chat-rail">
        <div className="rail-block">
          <div className="rail-head">Try asking</div>
          <div className="sample-list">
            {SAMPLES[user.role].map(s => (
              <button key={s} className="sample" onClick={() => send(s)}
                      disabled={busy}>{s}</button>
            ))}
          </div>
          <p className="rail-note">
            Or type your own question below — ask as many as you like.</p>
        </div>
      </aside>
    </div>
  )
}

function ToolResult({ result }) {
  if (!result) return null
  if (Array.isArray(result)) {
    return (
      <div className="table-scroll">
      <table className="data-table compact">
        <thead><tr><th>Student</th><th>Roll</th><th className="num">Attendance</th><th>Status</th></tr></thead>
        <tbody>{result.map(s => (
          <tr key={s.roll_number}>
            <td>{s.name}</td><td className="mono">{s.roll_number}</td>
            <td className="num">{s.attendance_percentage}%</td>
            <td>{s.below_75 ? <span className="pill warn">Below 75%</span>
                            : <span className="pill ok">Eligible</span>}</td>
          </tr>))}</tbody>
      </table>
      </div>
    )
  }
  if (result.subjects) {
    return (
      <div className="table-scroll">
      <table className="data-table compact">
        <thead><tr><th>Subject</th><th className="num">Attended</th><th className="num">Attendance</th></tr></thead>
        <tbody>{result.subjects.map(s => (
          <tr key={s.subject}><td>{s.subject}</td>
            <td className="num">{s.attended_classes}/{s.total_classes}</td>
            <td className={`num ${s.percentage < 75 ? 'bad' : ''}`}>{s.percentage}%</td></tr>))}
        </tbody>
      </table>
      </div>
    )
  }
  if (result.semesters) {
    const g4 = v => v <= 4 ? v : Math.min(4, 2.3 + (v - 5) * 0.34)
    return <Ledger rows={[
      ['Credits completed', result.total_credits, true],
      ['Overall GPA', `${g4(result.overall_gpa ?? result.cgpa).toFixed(2)} / 4.0`],
      ...result.semesters.map(x => [
        `Semester ${x.semester} GPA`, `${g4(x.sgpa).toFixed(2)} / 4.0`]),
    ]} />
  }
  if (result.latest !== undefined) {
    const l = result.latest
    if (!l) return null
    return <Ledger rows={[
      ['Month', fmtMonth(l.month)], ['Basic', rs(l.basic)],
      ['Allowances', rs(l.allowances)], ['Deductions', `− ${rs(l.deductions)}`],
      ['Net salary', rs(l.net), true],
      ['Status', l.status + (l.paid_on ? ` · paid ${fmtDate(l.paid_on)}` : '')],
    ]} />
  }
  if (result.employees) {
    return <Ledger rows={[
      ['Month', fmtMonth(result.month)], ['Employees', result.employees.length],
      ['Total net payroll', rs(result.total_net), true],
      ['Paid', rs(result.paid_net)], ['Pending', rs(result.pending_net)],
    ]} />
  }
  if (result.students && result.collected !== undefined) {
    return <Ledger rows={[
      ['Total fees', rs(result.total_amount)],
      ['Collected', rs(result.collected), true],
      ['Outstanding', rs(result.outstanding)],
      ['Students with balance', result.pending_count],
    ]} />
  }
  if (result.total_amount !== undefined) {
    return <Ledger rows={[
      ['Semester', result.semester], ['Total', rs(result.total_amount)],
      ['Paid', rs(result.paid_amount)], ['Balance', rs(result.balance), true],
      ['Status', `${result.status} · due ${fmtDate(result.due_date)}`],
    ]} />
  }
  if (result.id && result.subject) {
    return <Ledger rows={[['Ticket', `#${result.id}`], ['Subject', result.subject],
                          ['Status', result.status]]} />
  }
  return null
}
