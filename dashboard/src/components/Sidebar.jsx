import { NavLink } from 'react-router-dom'

const nav = [
  { section: 'Dashboard', items: [
    { to: '/', icon: '⚡', label: 'Overview' },
    { to: '/analytics', icon: '📊', label: 'Analytics' },
  ]},
  { section: 'Management', items: [
    { to: '/projects', icon: '📁', label: 'Projects' },
    { to: '/tasks', icon: '🎯', label: 'Tasks' },
    { to: '/agents', icon: '🤖', label: 'Agents' },
  ]},
]

export default function Sidebar({ onLogout }) {
  return (
    <aside className="w-60 bg-[#0d0d14] border-r border-white/[0.04] flex flex-col min-h-screen">
      <div className="px-5 py-5 flex items-center gap-3">
        <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-violet-600 to-violet-400 flex items-center justify-center text-white text-sm font-black shadow-lg shadow-violet-500/20">AF</div>
        <span className="text-lg font-bold bg-gradient-to-r from-violet-400 to-cyan-400 bg-clip-text text-transparent">AgentForge</span>
      </div>
      <nav className="flex-1 px-3 py-2 space-y-6 overflow-y-auto">
        {nav.map(({ section, items }) => (
          <div key={section}>
            <p className="px-3 mb-2 text-[10px] font-semibold uppercase tracking-[0.15em] text-gray-600">{section}</p>
            <div className="space-y-0.5">
              {items.map(({ to, icon, label }) => (
                <NavLink key={to} to={to} end={to === '/'}
                  className={({ isActive }) =>
                    `flex items-center gap-3 px-3 py-2.5 rounded-xl text-sm transition-all duration-150 ${
                      isActive
                        ? 'bg-violet-500/10 text-violet-400 font-medium border border-violet-500/15'
                        : 'text-gray-500 hover:text-gray-300 hover:bg-white/[0.03]'
                    }`}>
                  <span className="text-base">{icon}</span>{label}
                </NavLink>
              ))}
            </div>
          </div>
        ))}
      </nav>
      <div className="p-3 m-3 rounded-2xl bg-gradient-to-br from-violet-500/[0.08] to-cyan-500/[0.04] border border-violet-500/10">
        <p className="text-xs font-semibold text-violet-400">v0.1.0</p>
        <p className="text-[11px] text-gray-600 mt-0.5">5 agents active</p>
        <div className="mt-2 w-full bg-white/5 rounded-full h-1">
          <div className="bg-gradient-to-r from-violet-500 to-cyan-400 h-1 rounded-full" style={{ width: '65%' }}></div>
        </div>
      </div>
      <div className="px-3 pb-4">
        <button onClick={onLogout} className="w-full flex items-center gap-2 px-3 py-2.5 rounded-xl text-sm text-gray-600 hover:text-red-400 hover:bg-red-500/5 transition-all">
          <span>🚪</span> Sign Out
        </button>
      </div>
    </aside>
  )
}
