import { useState, useEffect, useRef } from 'react'
import { useNavigate, useLocation } from 'react-router-dom'
import { api } from '../lib/api'

const BREADCRUMB_MAP = {
  '/': 'Overview',
  '/projects': 'Projects',
  '/tasks': 'Tasks',
  '/agents': 'Agents',
  '/agents/create': 'Create Agent',
  '/analytics': 'Analytics',
  '/notes': 'Notes',
  '/todos': 'To Do',
  '/files': 'File Browser',
  '/keys': 'API Keys',
  '/teams': 'Teams',
  '/admin/models': 'Models & Keys',
  '/admin/users': 'Users',
}

export default function Header({ user }) {
  const navigate = useNavigate()
  const location = useLocation()
  const [notifOpen, setNotifOpen] = useState(false)
  const [notifications, setNotifications] = useState([])
  const [unreadCount, setUnreadCount] = useState(0)
  const [searchOpen, setSearchOpen] = useState(false)
  const [searchQuery, setSearchQuery] = useState('')
  const [searchResults, setSearchResults] = useState(null)
  const searchRef = useRef(null)
  const notifRef = useRef(null)

  useEffect(() => {
    loadUnreadCount()
    const interval = setInterval(loadUnreadCount, 30000)
    return () => clearInterval(interval)
  }, [])

  useEffect(() => {
    const handler = (e) => {
      if ((e.metaKey || e.ctrlKey) && e.key === 'k') {
        e.preventDefault()
        setSearchOpen(true)
        setTimeout(() => searchRef.current?.focus(), 50)
      }
      if (e.key === 'Escape') {
        setSearchOpen(false)
        setNotifOpen(false)
      }
    }
    window.addEventListener('keydown', handler)
    return () => window.removeEventListener('keydown', handler)
  }, [])

  const loadUnreadCount = async () => {
    try {
      const data = await api.getUnreadCount()
      setUnreadCount(data.count)
    } catch {}
  }

  const loadNotifications = async () => {
    try {
      const data = await api.getNotifications()
      setNotifications(data)
    } catch {}
  }

  const toggleNotifs = async () => {
    if (!notifOpen) await loadNotifications()
    setNotifOpen(!notifOpen)
  }

  const handleMarkRead = async (id) => {
    await api.markRead(id)
    setNotifications(notifications.map(n => n.id === id ? { ...n, read: true } : n))
    setUnreadCount(Math.max(0, unreadCount - 1))
  }

  const handleMarkAllRead = async () => {
    await api.markAllRead()
    setNotifications(notifications.map(n => ({ ...n, read: true })))
    setUnreadCount(0)
  }

  const handleSearch = async (q) => {
    setSearchQuery(q)
    if (q.length < 2) { setSearchResults(null); return }
    try {
      const data = await api.search(q)
      setSearchResults(data)
    } catch {
      setSearchResults({ projects: [], tasks: [], agents: [] })
    }
  }

  const handleSearchNavigate = (path) => {
    setSearchOpen(false)
    setSearchQuery('')
    setSearchResults(null)
    navigate(path)
  }

  // Breadcrumbs
  const pathParts = location.pathname.split('/').filter(Boolean)
  const breadcrumbs = []
  if (location.pathname === '/') {
    breadcrumbs.push({ label: 'Dashboard', path: '/' })
  } else {
    breadcrumbs.push({ label: 'Home', path: '/' })
    let accumulated = ''
    for (const part of pathParts) {
      accumulated += `/${part}`
      const label = BREADCRUMB_MAP[accumulated] || (part.length === 36 ? 'Detail' : part.charAt(0).toUpperCase() + part.slice(1))
      breadcrumbs.push({ label, path: accumulated })
    }
  }

  const NOTIF_ICONS = {
    task_completed: '✅',
    task_failed: '❌',
    pr_created: '🔗',
    audit_blocked: '🛑',
    scan_completed: '📡',
    team_invite: '👥',
    system: '💬',
  }

  return (
    <header className="h-14 border-b border-white/[0.04] bg-[#0d0d14]/80 backdrop-blur-md flex items-center justify-between px-6 sticky top-0 z-10">
      {/* Breadcrumbs */}
      <div className="flex items-center gap-2 text-sm">
        {breadcrumbs.map((b, i) => (
          <span key={b.path} className="flex items-center gap-2">
            {i > 0 && <span className="text-gray-700">/</span>}
            {i < breadcrumbs.length - 1 ? (
              <button onClick={() => navigate(b.path)} className="text-gray-500 hover:text-violet-400 transition-colors">{b.label}</button>
            ) : (
              <span className="text-gray-300 font-medium">{b.label}</span>
            )}
          </span>
        ))}
      </div>

      <div className="flex items-center gap-3">
        {/* Search trigger */}
        <button onClick={() => { setSearchOpen(true); setTimeout(() => searchRef.current?.focus(), 50) }}
          className="flex items-center gap-2 px-3 py-1.5 text-sm bg-white/[0.03] border border-white/[0.06] rounded-xl text-gray-600 hover:text-gray-400 hover:border-white/[0.1] transition-all">
          <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M21 21l-6-6m2-5a7 7 0 11-14 0 7 7 0 0114 0z" />
          </svg>
          <span className="text-xs">Search...</span>
          <kbd className="px-1.5 py-0.5 text-[10px] font-medium text-gray-600 bg-white/[0.04] border border-white/[0.08] rounded">⌘K</kbd>
        </button>

        {/* Notifications */}
        <div className="relative" ref={notifRef}>
          <button onClick={toggleNotifs} className="relative p-2 text-gray-600 hover:text-violet-400 hover:bg-violet-500/5 rounded-xl transition-all">
            <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M15 17h5l-1.405-1.405A2.032 2.032 0 0118 14.158V11a6.002 6.002 0 00-4-5.659V5a2 2 0 10-4 0v.341C7.67 6.165 6 8.388 6 11v3.159c0 .538-.214 1.055-.595 1.436L4 17h5m6 0v1a3 3 0 11-6 0v-1m6 0H9" />
            </svg>
            {unreadCount > 0 && (
              <span className="absolute -top-0.5 -right-0.5 min-w-[18px] h-[18px] flex items-center justify-center px-1 text-[10px] font-bold text-white bg-violet-500 rounded-full">
                {unreadCount > 99 ? '99+' : unreadCount}
              </span>
            )}
          </button>

          {notifOpen && (
            <>
              <div className="fixed inset-0 z-20" onClick={() => setNotifOpen(false)}></div>
              <div className="absolute right-0 top-12 z-30 w-80 bg-[#16161f] border border-white/[0.08] rounded-xl shadow-xl shadow-black/40 overflow-hidden">
                <div className="px-4 py-3 border-b border-white/[0.04] flex items-center justify-between">
                  <span className="text-sm font-medium text-white">Notifications</span>
                  {unreadCount > 0 && (
                    <button onClick={handleMarkAllRead} className="text-[10px] text-violet-400 hover:text-violet-300">Mark all read</button>
                  )}
                </div>
                <div className="max-h-80 overflow-y-auto">
                  {notifications.length === 0 ? (
                    <div className="px-4 py-8 text-center">
                      <p className="text-xs text-gray-600">No notifications yet</p>
                    </div>
                  ) : (
                    notifications.map(n => (
                      <button key={n.id} onClick={() => { if (!n.read) handleMarkRead(n.id); if (n.link) handleSearchNavigate(n.link) }}
                        className={`w-full text-left px-4 py-3 border-b border-white/[0.02] hover:bg-white/[0.02] transition-colors ${!n.read ? 'bg-violet-500/[0.03]' : ''}`}>
                        <div className="flex items-start gap-3">
                          <span className="text-sm mt-0.5">{NOTIF_ICONS[n.type] || '💬'}</span>
                          <div className="flex-1 min-w-0">
                            <p className={`text-xs font-medium truncate ${!n.read ? 'text-white' : 'text-gray-400'}`}>{n.title}</p>
                            {n.message && <p className="text-[10px] text-gray-600 truncate mt-0.5">{n.message}</p>}
                            <p className="text-[10px] text-gray-700 mt-1">{new Date(n.created_at).toLocaleString()}</p>
                          </div>
                          {!n.read && <span className="w-2 h-2 bg-violet-500 rounded-full mt-1.5 flex-shrink-0"></span>}
                        </div>
                      </button>
                    ))
                  )}
                </div>
              </div>
            </>
          )}
        </div>

        <div className="h-6 w-px bg-white/[0.06]"></div>
        <button onClick={() => navigate('/profile')} className="flex items-center gap-2 hover:opacity-80 transition-opacity">
          <div className="w-8 h-8 rounded-lg bg-gradient-to-br from-violet-500 to-cyan-500 flex items-center justify-center text-white text-xs font-bold shadow-sm shadow-violet-500/20">
            {user?.role?.[0]?.toUpperCase() || 'U'}
          </div>
          <span className="text-xs text-gray-500 capitalize">{user?.role || 'user'}</span>
        </button>
      </div>

      {/* Search Modal */}
      {searchOpen && (
        <>
          <div className="fixed inset-0 z-40 bg-black/50 backdrop-blur-sm" onClick={() => { setSearchOpen(false); setSearchQuery(''); setSearchResults(null) }}></div>
          <div className="fixed top-[20%] left-1/2 -translate-x-1/2 z-50 w-[520px]">
            <div className="bg-[#16161f] border border-white/[0.08] rounded-2xl shadow-2xl shadow-black/60 overflow-hidden">
              <div className="flex items-center gap-3 px-4 py-3 border-b border-white/[0.04]">
                <svg className="w-5 h-5 text-gray-600" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M21 21l-6-6m2-5a7 7 0 11-14 0 7 7 0 0114 0z" />
                </svg>
                <input ref={searchRef} value={searchQuery} onChange={e => handleSearch(e.target.value)}
                  placeholder="Search projects, tasks, agents..." autoFocus
                  className="flex-1 bg-transparent text-sm text-gray-300 placeholder-gray-600 focus:outline-none" />
                <kbd className="px-1.5 py-0.5 text-[10px] text-gray-600 bg-white/[0.04] border border-white/[0.08] rounded">ESC</kbd>
              </div>

              {searchResults && (
                <div className="max-h-72 overflow-y-auto p-2">
                  {searchResults.projects?.length > 0 && (
                    <div>
                      <p className="px-3 py-1 text-[10px] font-semibold uppercase text-gray-600">Projects</p>
                      {searchResults.projects.map(p => (
                        <button key={p.id} onClick={() => handleSearchNavigate(`/projects/${p.id}`)}
                          className="w-full text-left px-3 py-2 rounded-lg hover:bg-white/[0.04] flex items-center gap-3">
                          <span className="text-sm">📁</span>
                          <div><p className="text-sm text-white">{p.name}</p>{p.description && <p className="text-[10px] text-gray-600">{p.description}</p>}</div>
                        </button>
                      ))}
                    </div>
                  )}
                  {searchResults.tasks?.length > 0 && (
                    <div>
                      <p className="px-3 py-1 text-[10px] font-semibold uppercase text-gray-600 mt-2">Tasks</p>
                      {searchResults.tasks.map(t => (
                        <button key={t.id} onClick={() => handleSearchNavigate('/tasks')}
                          className="w-full text-left px-3 py-2 rounded-lg hover:bg-white/[0.04] flex items-center gap-3">
                          <span className="text-sm">🎯</span>
                          <p className="text-sm text-white">{t.title}</p>
                        </button>
                      ))}
                    </div>
                  )}
                  {(!searchResults.projects?.length && !searchResults.tasks?.length) && (
                    <p className="px-3 py-6 text-xs text-gray-600 text-center">No results for "{searchQuery}"</p>
                  )}
                </div>
              )}

              {!searchResults && searchQuery.length === 0 && (
                <div className="p-4 space-y-1">
                  <p className="text-[10px] font-semibold uppercase text-gray-600 mb-2">Quick Links</p>
                  {[
                    { icon: '📁', label: 'Projects', path: '/projects' },
                    { icon: '🎯', label: 'Tasks', path: '/tasks' },
                    { icon: '🤖', label: 'Agents', path: '/agents' },
                    { icon: '📂', label: 'File Browser', path: '/files' },
                  ].map(l => (
                    <button key={l.path} onClick={() => handleSearchNavigate(l.path)}
                      className="w-full text-left px-3 py-2 rounded-lg hover:bg-white/[0.04] flex items-center gap-3 text-sm text-gray-400">
                      <span>{l.icon}</span>{l.label}
                    </button>
                  ))}
                </div>
              )}
            </div>
          </div>
        </>
      )}
    </header>
  )
}
