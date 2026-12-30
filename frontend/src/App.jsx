import { useEffect, useRef, useState } from 'react'
import { api, initials, fmtDate } from './api.js'
import { Icon, Logo, ErrorBoundary } from './ui.jsx'
import { Auth } from './auth.jsx'
import { Assistant } from './chat.jsx'
import { StudentDashboard, AttendancePage, FeesPage, TimetablePage,
         CoursesPage, ResultsPage, LibraryPage, TransportPage,
         NoticesPage, LeavePage, TicketsPage, ProfilePage }
  from './pages/student.jsx'
import { FacultyDashboard, FacultyClass, MySalary } from './pages/faculty.jsx'
import { AdminDashboard, AdminStudents, AdminFees, AdminSalaries,
         AdminNotices, AdminRequests, AdminEval, KnowledgePage }
  from './pages/admin.jsx'

/* Every module is listed for every user of the role — new accounts see
   the same complete menu as the seeded accounts. */
const NAV = {
  student: [
    ['Overview', [
      ['dashboard', 'Dashboard', 'grid'],
      ['assistant', 'Aurora Assistant', 'spark'],
    ]],
    ['Academics', [
      ['attendance', 'Attendance', 'checkCircle'],
      ['timetable', 'Timetable', 'calendar'],
      ['courses', 'Courses', 'book'],
      ['results', 'Results', 'award'],
      ['library', 'Library', 'library'],
    ]],
    ['Campus life', [
      ['fees', 'Fees', 'fees'],
      ['transport', 'Transport', 'bus'],
      ['notices', 'Notices', 'bell'],
    ]],
    ['Requests', [
      ['leave', 'Leave', 'calendar'],
      ['tickets', 'Support tickets', 'ticket'],
      ['knowledge', 'Official documents', 'doc'],
      ['profile', 'Profile', 'user'],
    ]],
  ],
  faculty: [
    ['Overview', [
      ['dashboard', 'Dashboard', 'grid'],
      ['assistant', 'Aurora Assistant', 'spark'],
    ]],
    ['Teaching', [
      ['class', 'My class', 'users'],
      ['timetable', 'Timetable', 'calendar'],
      ['courses', 'My courses', 'book'],
    ]],
    ['University', [
      ['salary', 'My salary', 'salary'],
      ['notices', 'Notices', 'bell'],
      ['tickets', 'Support tickets', 'ticket'],
      ['knowledge', 'Official documents', 'doc'],
      ['profile', 'Profile', 'user'],
    ]],
  ],
  admin: [
    ['Overview', [
      ['dashboard', 'Dashboard', 'grid'],
      ['assistant', 'Aurora Assistant', 'spark'],
    ]],
    ['Manage', [
      ['students', 'Students', 'users'],
      ['fees', 'Fees', 'fees'],
      ['salaries', 'Salaries', 'salary'],
      ['notices', 'Notices', 'bell'],
      ['requests', 'Leave & tickets', 'ticket'],
    ]],
    ['University', [
      ['timetable', 'Timetable', 'calendar'],
      ['courses', 'Courses', 'book'],
      ['knowledge', 'Official documents', 'doc'],
      ['eval', 'Quality check', 'eval'],
      ['profile', 'Profile', 'user'],
    ]],
  ],
}
const navItems = (role) => NAV[role].flatMap(([, items]) => items)
const PAGE_META = {
  dashboard: ['Aurora Portal', 'Dashboard'],
  assistant: ['Aurora Assistant', 'Ask Aurora'],
  attendance: ['Academics', 'My Attendance'],
  timetable: ['Academics', 'Timetable'],
  courses: ['Academics', 'Courses'],
  results: ['Academics', 'Results'],
  library: ['Academics', 'Library'],
  fees: ['Campus life', 'Fees'],
  transport: ['Campus life', 'Transport'],
  notices: ['University', 'Notices'],
  leave: ['Requests', 'Leave'],
  tickets: ['Requests', 'Support tickets'],
  class: ['Teaching', 'My Class'],
  salary: ['University', 'My Salary'],
  students: ['Manage', 'Students'],
  salaries: ['Manage', 'Salary Management'],
  requests: ['Manage', 'Leave & Tickets'],
  knowledge: ['Reference', 'Official Documents'],
  eval: ['Admin', 'Quality Check'],
  profile: ['Account', 'My Profile'],
}

const storedUser = () => {
  try {
    const u = JSON.parse(localStorage.getItem('aurora_user') || 'null')
    return u && NAV[u.role] ? u : null
  } catch { return null }
}

export default function App() {
  const [user, setUser] = useState(storedUser)
  const [token, setToken] = useState(localStorage.getItem('aurora_token') || '')
  const [page, setPage] = useState('dashboard')
  const [assistantOpen, setAssistantOpen] = useState(false)
  const [menuOpen, setMenuOpen] = useState(false)
  const [notif, setNotif] = useState({ items: [], unread: 0 })
  const [notifOpen, setNotifOpen] = useState(false)
  const [profileOpen, setProfileOpen] = useState(false)
  const [search, setSearch] = useState('')
  const [searchResults, setSearchResults] = useState(null)
  const searchTimer = useRef(null)

  const login = (data) => {
    setUser(data.user); setToken(data.token); setPage('dashboard')
    localStorage.setItem('aurora_user', JSON.stringify(data.user))
    localStorage.setItem('aurora_token', data.token)
  }
  const logout = () => {
    setUser(null); setToken(''); setAssistantOpen(false)
    localStorage.removeItem('aurora_user')
    localStorage.removeItem('aurora_token')
  }
  const go = (p) => { setPage(p === 'hostel' ? 'dashboard' : p); setMenuOpen(false); setNotifOpen(false)
                      setProfileOpen(false); setSearchResults(null); setSearch('') }

  useEffect(() => {
    if (user && !navItems(user.role).some(([id]) => id === page)) {
      setPage('dashboard')
    }
  }, [user?.role]) // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    if (!user || !token) return
    let live = true
    api('/api/me', {}, token)
      .then(me => { if (live) setUser(me) })
      .catch(e => { if (live && e.status === 401) logout() })
    api('/api/notifications', {}, token)
      .then(n => { if (live) setNotif(n) }).catch(() => {})
    return () => { live = false }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [token, page])

  useEffect(() => {
    const onKey = (e) => { if (e.key === 'Escape') setAssistantOpen(false) }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [])

  if (!user) return <Auth onLogin={login} />
  const [kicker, title] = PAGE_META[page] || ['', '']
  const today = new Date().toLocaleDateString('en-IN',
    { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric' })

  const onSearch = (value) => {
    setSearch(value)
    clearTimeout(searchTimer.current)
    if (value.trim().length < 2) { setSearchResults(null); return }
    searchTimer.current = setTimeout(() => {
      api(`/api/search?q=${encodeURIComponent(value.trim())}`, {}, token)
        .then(setSearchResults).catch(() => setSearchResults(null))
    }, 250)
  }
  const pageMatches = search.trim().length >= 2
    ? navItems(user.role).filter(([, label]) =>
        label.toLowerCase().includes(search.trim().toLowerCase()))
    : []
  const markAllRead = async () => {
    try {
      await api('/api/notifications/read-all', { method: 'POST' }, token)
      setNotif(n => ({ items: n.items.map(i => ({ ...i, read: true })), unread: 0 }))
    } catch { /* notice stays */ }
  }

  const renderPage = () => {
    const props = { token, user, go, openAssistant: () => setAssistantOpen(true) }
    switch (page) {
      case 'dashboard':
        return user.role === 'student' ? <StudentDashboard {...props} />
          : user.role === 'faculty' ? <FacultyDashboard {...props} />
          : <AdminDashboard {...props} />
      case 'assistant': return <Assistant token={token} user={user} />
      case 'attendance': return <AttendancePage {...props} />
      case 'timetable': return <TimetablePage {...props} />
      case 'courses': return <CoursesPage {...props} />
      case 'results': return <ResultsPage {...props} />
      case 'library': return <LibraryPage {...props} />
      case 'fees': return user.role === 'admin'
        ? <AdminFees token={token} /> : <FeesPage token={token} />
      case 'transport': return <TransportPage {...props} />
      case 'notices': return user.role === 'admin'
        ? <AdminNotices token={token} /> : <NoticesPage token={token} />
      case 'leave': return <LeavePage {...props} />
      case 'tickets': return <TicketsPage {...props} />
      case 'class': return <FacultyClass token={token} />
      case 'salary': return <MySalary token={token} />
      case 'students': return <AdminStudents token={token} />
      case 'salaries': return <AdminSalaries token={token} />
      case 'requests': return <AdminRequests token={token} />
      case 'knowledge': return <KnowledgePage token={token} user={user} />
      case 'eval': return <AdminEval token={token} />
      case 'profile': return <ProfilePage token={token} user={user}
        onUserUpdate={(u) => { setUser(u)
          localStorage.setItem('aurora_user', JSON.stringify(u)) }} />
      default: return <StudentDashboard {...props} />
    }
  }

  return (
    <div className="shell">
      <aside className={menuOpen ? 'sidebar open' : 'sidebar'}>
        <div className="brand">
          <Logo />
          <div>
            <div className="brand-name">AURORA</div>
            <div className="brand-sub">Deemed-to-be-University</div>
          </div>
          <button className="icon-btn sidebar-close" title="Close menu"
                  onClick={() => setMenuOpen(false)}>
            <Icon name="x" size={18} /></button>
        </div>
        <nav className="nav">
          {NAV[user.role].map(([section, items]) => (
            <div key={section} className="nav-section">
              <div className="nav-label">{section}</div>
              {items.map(([id, label, icon]) => (
                <button key={id}
                        className={page === id ? 'nav-item active' : 'nav-item'}
                        onClick={() => go(id)}>
                  <Icon name={icon} size={18} /><span>{label}</span>
                  {id === 'assistant' && <span className="nav-ai">AI</span>}
                </button>
              ))}
            </div>
          ))}
        </nav>
        <div className="side-user">
          <div className="avatar">{initials(user.name)}</div>
          <div className="side-user-meta">
            <div className="side-user-name">{user.name}</div>
            <div className="side-user-role">
              {user.role}{user.department ? ` · ${user.department}` : ''}</div>
          </div>
          <button className="icon-btn" title="Sign out" onClick={logout}>
            <Icon name="logout" size={17} />
          </button>
        </div>
      </aside>
      {menuOpen && <div className="scrim" onClick={() => setMenuOpen(false)} />}

      <div className="content">
        <header className="topbar">
          <button className="icon-btn menu-btn" title="Menu"
                  onClick={() => setMenuOpen(true)}>
            <Icon name="menu" size={20} /></button>
          <div className="topbar-title">
            <div className="kicker">{kicker}</div>
            <h1>{title}</h1>
          </div>

          <div className="topbar-search">
            <Icon name="search" size={16} />
            <input value={search} placeholder="Search pages, notices, courses…"
                   onChange={e => onSearch(e.target.value)} />
            {(searchResults || pageMatches.length > 0) && (
              <div className="search-dropdown">
                {pageMatches.map(([id, label, icon]) => (
                  <button key={id} onClick={() => go(id)}>
                    <Icon name={icon} size={15} /> {label}
                    <span className="dim small">Page</span></button>
                ))}
                {searchResults?.notices.map(n => (
                  <button key={`n${n.id}`} onClick={() => go('notices')}>
                    <Icon name="bell" size={15} /> {n.title}
                    <span className="dim small">Notice</span></button>
                ))}
                {searchResults?.courses.map(c => (
                  <button key={`c${c.id}`} onClick={() => go('courses')}>
                    <Icon name="book" size={15} /> {c.name}
                    <span className="dim small">{c.code}</span></button>
                ))}
                {searchResults?.documents.map(d => (
                  <button key={d.title} onClick={() => go('knowledge')}>
                    <Icon name="doc" size={15} /> {d.title}
                    <span className="dim small">Document</span></button>
                ))}
                {pageMatches.length === 0 && searchResults &&
                 !searchResults.notices.length && !searchResults.courses.length &&
                 !searchResults.documents.length && (
                  <div className="search-empty">No matches for “{search}”</div>)}
              </div>
            )}
          </div>

          <div className="topbar-actions">
            {/* Main assistant entry — top right, impossible to miss */}
            <button className="btn-assistant"
                    onClick={() => setAssistantOpen(true)}>
              <Icon name="spark" size={17} />
              <span>Aurora Assistant</span>
            </button>

            <div className="topbar-pop-wrap">
              <button className="icon-btn bell-btn" title="Notifications"
                      onClick={() => { setNotifOpen(v => !v); setProfileOpen(false) }}>
                <Icon name="bell" size={19} />
                {notif.unread > 0 && <span className="badge">{notif.unread}</span>}
              </button>
              {notifOpen && (
                <div className="popover notif-pop">
                  <div className="popover-head">
                    <b>Notifications</b>
                    {notif.unread > 0 && (
                      <button className="link-btn small" onClick={markAllRead}>
                        Mark all read</button>)}
                  </div>
                  {notif.items.length === 0
                    ? <p className="empty">Nothing new right now.</p>
                    : notif.items.map(n => (
                      <button key={n.key}
                              className={n.read ? 'notif-item' : 'notif-item unread'}
                              onClick={() => go(n.page)}>
                        <span className="pill neutral">{n.kind}</span>
                        <span className="notif-text">
                          <b>{n.title}</b>
                          <small>{n.detail} · {fmtDate(n.at)}</small>
                        </span>
                      </button>
                    ))}
                </div>
              )}
            </div>

            <div className="topbar-pop-wrap">
              <button className="profile-btn" title="Account"
                      onClick={() => { setProfileOpen(v => !v); setNotifOpen(false) }}>
                <span className="avatar">{initials(user.name)}</span>
                <span className="profile-btn-meta">
                  <b>{user.name}</b><small>{user.role}</small>
                </span>
              </button>
              {profileOpen && (
                <div className="popover profile-pop">
                  <div className="popover-head"><b>{user.name}</b></div>
                  <p className="dim small" style={{ padding: '0 14px 8px' }}>
                    {user.email}</p>
                  <button className="pop-item" onClick={() => go('profile')}>
                    <Icon name="user" size={16} /> My profile</button>
                  <button className="pop-item" onClick={() => go('assistant')}>
                    <Icon name="spark" size={16} /> Aurora Assistant</button>
                  <button className="pop-item" onClick={logout}>
                    <Icon name="logout" size={16} /> Sign out</button>
                </div>
              )}
            </div>
          </div>
        </header>

        <main className="main" key={page}>
          <ErrorBoundary>{renderPage()}</ErrorBoundary>
        </main>
        <footer className="foot">
          <span>Aurora University · Smart Integrated Digital University System</span>
          <span className="foot-mode">{today}</span>
        </footer>
      </div>

      {/* Assistant slide-over — works from every page, keeps page state */}
      <div className={assistantOpen ? 'assistant-drawer open' : 'assistant-drawer'}
           aria-hidden={!assistantOpen}>
        <div className="drawer-head">
          <div className="drawer-title">
            <span className="bot-mark"><Icon name="spark" size={16} /></span>
            <div>
              <b>Aurora Assistant</b>
              <small>Attendance · fees · leave · policies</small>
            </div>
          </div>
          <div className="drawer-actions">
            <button className="link-btn small"
                    onClick={() => { setAssistantOpen(false); go('assistant') }}>
              Open full page</button>
            <button className="icon-btn" title="Close assistant"
                    onClick={() => setAssistantOpen(false)}>
              <Icon name="x" size={18} /></button>
          </div>
        </div>
        <Assistant token={token} user={user} compact />
      </div>
      {assistantOpen && (
        <div className="scrim drawer-scrim" onClick={() => setAssistantOpen(false)} />)}
    </div>
  )
}
