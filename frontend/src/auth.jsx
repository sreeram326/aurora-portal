import { useState } from 'react'
import { api } from './api.js'
import { Icon, Logo } from './ui.jsx'

/** SIDUS-style sign-in: university wordmark, Welcome to AURORA, centered
 * card, security notice. Modes: login, register, forgot password. */
export function Auth({ onLogin }) {
  const [mode, setMode] = useState('login')
  const [form, setForm] = useState(
    { name: '', email: '', password: '', role: 'student' })
  const [showPw, setShowPw] = useState(false)
  const [err, setErr] = useState('')
  const [notice, setNotice] = useState('')
  const [busy, setBusy] = useState(false)

  const switchMode = (m) => { setMode(m); setErr(''); setNotice('') }
  const submit = async (e) => {
    e.preventDefault(); setErr(''); setNotice(''); setBusy(true)
    try {
      if (mode === 'forgot') {
        const r = await api('/api/auth/forgot-password',
          { method: 'POST', body: JSON.stringify({ email: form.email }) })
        setNotice(r.message)
      } else {
        const path = mode === 'login' ? '/api/auth/login' : '/api/auth/register'
        onLogin(await api(path,
          { method: 'POST', body: JSON.stringify(form) }))
      }
    } catch (e2) { setErr(e2.message) } finally { setBusy(false) }
  }

  return (
    <div className="auth">
      <header className="auth-top">
        <div className="auth-wordmark">
          <span className="auth-wordmark-name">AURORA</span>
          <span className="auth-wordmark-sub">DEEMED-TO-BE-UNIVERSITY</span>
        </div>
        <Logo className="logo-plate logo-plate-auth" />
      </header>

      <main className="auth-main">
        <div className="auth-welcome">
          <div className="auth-welcome-small">Welcome to</div>
          <h1 className="auth-title">AURORA</h1>
          <div className="auth-divider" />
          <p className="auth-tagline">
            Smart Integrated Digital University System</p>
        </div>

        <section className="auth-card">
          <h2>{mode === 'login' ? 'Sign in to your account'
               : mode === 'register' ? 'Create your account'
               : 'Reset your password'}</h2>
          <p className="auth-card-sub">
            {mode === 'login'
              ? 'Use your university email to continue to the portal.'
              : mode === 'register'
              ? 'Register with your university email to open the portal.'
              : 'Enter your university email and we will send a secure reset link.'}
          </p>

          <form onSubmit={submit} className="form">
            {mode === 'register' && <>
              <label>Full name
                <input required minLength={2} autoComplete="name"
                       value={form.name} placeholder="Your full name"
                       onChange={e => setForm({ ...form, name: e.target.value })} />
              </label>
              <label>I am a
                <select value={form.role}
                        onChange={e => setForm({ ...form, role: e.target.value })}>
                  <option value="student">Student</option>
                  <option value="faculty">Faculty</option>
                </select>
              </label>
            </>}
            <label>User ID or Email
              <span className="input-icon">
                <Icon name="mail" size={17} />
                <input required type="email" autoComplete="email"
                       value={form.email} placeholder="you@aurora.edu.in"
                       onChange={e => setForm({ ...form, email: e.target.value })} />
              </span>
            </label>
            {mode !== 'forgot' && (
              <label>Password
                <span className="input-icon">
                  <Icon name="lock" size={17} />
                  <input required type={showPw ? 'text' : 'password'}
                         minLength={mode === 'register' ? 6 : undefined}
                         autoComplete={mode === 'login'
                           ? 'current-password' : 'new-password'}
                         value={form.password} placeholder="Enter your password"
                         onChange={e => setForm({ ...form, password: e.target.value })} />
                  <button type="button" className="pw-toggle"
                          title={showPw ? 'Hide password' : 'Show password'}
                          onClick={() => setShowPw(v => !v)}>
                    <Icon name={showPw ? 'eyeOff' : 'eye'} size={18} />
                  </button>
                </span>
              </label>
            )}
            {mode === 'login' && (
              <div className="auth-row">
                <span className="dim small">Students · Faculty · Admin</span>
                <button type="button" className="link-btn small"
                        onClick={() => switchMode('forgot')}>
                  Forgot password?</button>
              </div>
            )}
            {err && <div className="error">{err}</div>}
            {notice && <div className="notice">{notice}</div>}
            <button className="btn-primary wide btn-signin" disabled={busy}>
              {busy ? 'Please wait…'
                : mode === 'login' ? 'Sign in'
                : mode === 'register' ? 'Create account'
                : 'Send reset link'}
            </button>
          </form>

          <div className="auth-switch">
            {mode === 'login' && <>
              New to the portal?{' '}
              <button className="link-btn" onClick={() => switchMode('register')}>
                Create an account</button></>}
            {mode === 'register' && <>
              Already have an account?{' '}
              <button className="link-btn" onClick={() => switchMode('login')}>
                Sign in</button></>}
            {mode === 'forgot' && (
              <button className="link-btn" onClick={() => switchMode('login')}>
                Back to sign in</button>)}
          </div>

          <div className="auth-security">
            <Icon name="shield" size={16} />
            <span>For security, sign-ins are recorded in the university audit
              log, visible to university administrators.</span>
          </div>
        </section>
      </main>

      <footer className="auth-foot">
        <span>Secure access · Aurora University</span>
        <span>© 2026 Aurora University. All rights reserved.</span>
      </footer>
    </div>
  )
}
