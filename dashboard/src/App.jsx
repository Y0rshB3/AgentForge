import { Routes, Route, NavLink } from 'react-router-dom'
import Projects from './pages/Projects'
import Tasks from './pages/Tasks'
import Agents from './pages/Agents'
import Metrics from './pages/Metrics'

const navItems = [
  { to: '/', label: 'Proyectos' },
  { to: '/tasks', label: 'Tareas' },
  { to: '/agents', label: 'Agentes' },
  { to: '/metrics', label: 'Métricas' },
]

export default function App() {
  return (
    <div className="min-h-screen flex">
      {/* Sidebar */}
      <nav className="w-56 bg-gray-900 border-r border-gray-800 p-4 flex flex-col gap-1">
        <h1 className="text-xl font-bold text-brand-500 mb-6">AgentForge</h1>
        {navItems.map(({ to, label }) => (
          <NavLink
            key={to}
            to={to}
            end={to === '/'}
            className={({ isActive }) =>
              `px-3 py-2 rounded-lg text-sm transition-colors ${
                isActive
                  ? 'bg-brand-600/20 text-brand-500 font-medium'
                  : 'text-gray-400 hover:text-gray-200 hover:bg-gray-800'
              }`
            }
          >
            {label}
          </NavLink>
        ))}
      </nav>

      {/* Content */}
      <main className="flex-1 p-6 overflow-auto">
        <Routes>
          <Route path="/" element={<Projects />} />
          <Route path="/tasks" element={<Tasks />} />
          <Route path="/agents" element={<Agents />} />
          <Route path="/metrics" element={<Metrics />} />
        </Routes>
      </main>
    </div>
  )
}
