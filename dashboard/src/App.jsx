import { useState } from 'react'
import { Routes, Route } from 'react-router-dom'
import Sidebar from './components/Sidebar'
import Header from './components/Header'
import Login from './pages/Login'
import Dashboard from './pages/Dashboard'
import Projects from './pages/Projects'
import Tasks from './pages/Tasks'
import Agents from './pages/Agents'
import Analytics from './pages/Analytics'
import Notes from './pages/Notes'
import Todos from './pages/Todos'
import FileBrowser from './pages/FileBrowser'
import CreateAgent from './pages/CreateAgent'
import AdminModels from './pages/AdminModels'
import AdminUsers from './pages/AdminUsers'
import UserKeys from './pages/UserKeys'
import Teams from './pages/Teams'
import ProjectDetail from './pages/ProjectDetail'
import NotFound from './pages/NotFound'
import TaskDetail from './pages/TaskDetail'
import CliSetup from './pages/CliSetup'
import CliAuthorize from './pages/CliAuthorize'
import Profile from './pages/Profile'
import ToastNotifications from './components/ToastNotifications'

export default function App() {
  const [user, setUser] = useState(() => {
    const stored = localStorage.getItem('user')
    return stored ? JSON.parse(stored) : null
  })

  const handleLogin = (data) => setUser({ id: data.user_id, role: data.role })
  const handleLogout = () => { localStorage.removeItem('token'); localStorage.removeItem('user'); setUser(null) }

  if (!user) return <Login onLogin={handleLogin} />

  return (
    <div className="flex min-h-screen bg-[#0a0a0f]">
      <Sidebar onLogout={handleLogout} user={user} />
      <div className="flex-1 flex flex-col min-w-0">
        <Header user={user} />
        <main className="flex-1 p-6 overflow-auto">
          <Routes>
            <Route path="/" element={<Dashboard />} />
            <Route path="/projects" element={<Projects />} />
            <Route path="/tasks" element={<Tasks />} />
            <Route path="/tasks/:id" element={<TaskDetail />} />
            <Route path="/agents" element={<Agents />} />
            <Route path="/agents/create" element={<CreateAgent />} />
            <Route path="/analytics" element={<Analytics />} />
            <Route path="/notes" element={<Notes />} />
            <Route path="/todos" element={<Todos />} />
            <Route path="/files" element={<FileBrowser />} />
            <Route path="/keys" element={<UserKeys />} />
            <Route path="/teams" element={<Teams />} />
            <Route path="/projects/:id" element={<ProjectDetail />} />
            <Route path="/cli" element={<CliSetup />} />
            <Route path="/cli/authorize" element={<CliAuthorize />} />
            <Route path="/profile" element={<Profile />} />
            <Route path="/admin/models" element={<AdminModels />} />
            <Route path="/admin/users" element={<AdminUsers />} />
            <Route path="*" element={<NotFound />} />
          </Routes>
        </main>
      </div>
      <ToastNotifications />
    </div>
  )
}
