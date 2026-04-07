import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { api } from '../lib/api'
import { useApi } from '../hooks/useApi'

const COLS = [
  { key: 'pending', label: 'Pending', dot: 'bg-gray-500' },
  { key: 'in_progress', label: 'In Progress', dot: 'bg-amber-400' },
  { key: 'review', label: 'Review', dot: 'bg-violet-400' },
  { key: 'completed', label: 'Completed', dot: 'bg-emerald-400' },
]

const PRIORITIES = ['low', 'medium', 'high', 'critical']

export default function Tasks() {
  const { data: tasks, loading, refetch } = useApi(api.getTasks)
  const { data: projects } = useApi(api.getProjects)
  const [showForm, setShowForm] = useState(false)
  const [creating, setCreating] = useState(false)
  const [form, setForm] = useState({ project_id: '', title: '', description: '', priority: 'medium' })
  const [result, setResult] = useState(null)
  const navigate = useNavigate()

  const handleCreate = async (e) => {
    e.preventDefault()
    if (!form.project_id) return
    setCreating(true)
    setResult(null)
    try {
      await api.createTask(form)
      setResult({ success: true, message: 'Task created! Waiting for a worker to pick it up...' })
      setShowForm(false)
      setForm({ project_id: '', title: '', description: '', priority: 'medium' })
      refetch()
    } catch (err) {
      setResult({ success: false, message: err.message })
    } finally {
      setCreating(false)
    }
  }

  if (loading) return <div className="flex items-center justify-center h-64"><div className="w-6 h-6 border-2 border-violet-500/30 border-t-violet-500 rounded-full animate-spin"></div></div>

  const grouped = {}
  COLS.forEach(c => (grouped[c.key] = []))
  tasks?.forEach(t => { const k = grouped[t.status] ? t.status : 'pending'; grouped[k].push(t) })

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h2 className="text-xl font-bold text-white">Tasks</h2>
        <button onClick={() => setShowForm(!showForm)} className="btn-glow">+ New Task</button>
      </div>

      {result && (
        <div className={`card p-4 ${result.success ? 'border-emerald-500/20 bg-emerald-500/5' : 'border-red-500/20 bg-red-500/5'}`}>
          <div className="flex items-center justify-between">
            <p className={`text-xs ${result.success ? 'text-emerald-400' : 'text-red-400'}`}>{result.message}</p>
            <button onClick={() => setResult(null)} className="text-xs text-gray-600">Dismiss</button>
          </div>
        </div>
      )}

      {showForm && (
        <form onSubmit={handleCreate} className="card p-5 space-y-4">
          <h3 className="font-semibold text-white">Create Task</h3>
          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-medium text-gray-500 mb-1.5">Project *</label>
              <select value={form.project_id} onChange={e => setForm({...form, project_id: e.target.value})} className="input-dark" required>
                <option value="">Select project...</option>
                {(projects || []).map(p => (
                  <option key={p.id} value={p.id}>{p.name}</option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-xs font-medium text-gray-500 mb-1.5">Priority</label>
              <select value={form.priority} onChange={e => setForm({...form, priority: e.target.value})} className="input-dark">
                {PRIORITIES.map(p => <option key={p} value={p}>{p.charAt(0).toUpperCase() + p.slice(1)}</option>)}
              </select>
            </div>
            <div className="col-span-2">
              <label className="block text-xs font-medium text-gray-500 mb-1.5">Task Title *</label>
              <input value={form.title} onChange={e => setForm({...form, title: e.target.value})} required
                placeholder="Agregar autenticación OAuth a la API" className="input-dark" />
            </div>
            <div className="col-span-2">
              <label className="block text-xs font-medium text-gray-500 mb-1.5">Description *</label>
              <textarea value={form.description} onChange={e => setForm({...form, description: e.target.value})} required rows={4}
                placeholder="Describe what needs to be done. The AI agents will use this to plan and execute the work..."
                className="input-dark resize-none" />
            </div>
          </div>
          <div className="flex gap-2">
            <button type="submit" disabled={creating} className="btn-glow flex items-center gap-2 disabled:opacity-50">
              {creating ? <><span className="w-3 h-3 border-2 border-white/30 border-t-white rounded-full animate-spin"></span> Creating...</> : 'Create Task'}
            </button>
            <button type="button" onClick={() => setShowForm(false)} className="text-sm text-gray-500 hover:text-gray-300">Cancel</button>
          </div>
          <p className="text-[10px] text-gray-700">The task will be queued and assigned to a connected worker. Make sure <code className="text-violet-400">agentforge connect</code> is running.</p>
        </form>
      )}

      <div className="grid grid-cols-4 gap-4">
        {COLS.map(col => (
          <div key={col.key}>
            <div className="flex items-center gap-2 mb-3">
              <div className={`w-2 h-2 rounded-full ${col.dot}`}></div>
              <span className="text-sm font-semibold text-gray-400">{col.label}</span>
              <span className="text-xs text-gray-700 bg-white/5 rounded-full px-2 py-0.5">{grouped[col.key].length}</span>
            </div>
            <div className="space-y-2 min-h-[200px]">
              {grouped[col.key].map(t => (
                <div key={t.id} onClick={() => navigate(`/tasks/${t.id}`)} className="card-glow p-4 cursor-pointer">
                  <p className="text-sm font-medium text-gray-300 leading-snug">{t.title}</p>
                  {t.description && <p className="text-[10px] text-gray-600 mt-1.5 line-clamp-2">{t.description}</p>}
                  <div className="flex items-center gap-2 mt-3">
                    <span className={`badge text-[10px] ${
                      t.priority === 'critical' ? 'badge-error' :
                      t.priority === 'high' ? 'badge-warning' :
                      t.priority === 'medium' ? 'badge-info' : 'badge-neutral'
                    }`}>{t.priority}</span>
                    {t.total_tokens > 0 && <span className="text-[10px] text-gray-700">{t.total_tokens.toLocaleString()} tok</span>}
                  </div>
                  {t.error_message && <p className="text-[10px] text-red-400/80 mt-2 truncate">{t.error_message}</p>}
                  {t.pr_url && <a href={t.pr_url} target="_blank" rel="noopener noreferrer" className="text-xs text-violet-400 hover:text-violet-300 mt-2 block font-medium">View PR →</a>}
                </div>
              ))}
              {grouped[col.key].length === 0 && (
                <div className="text-center py-8 text-gray-700 text-xs">No tasks</div>
              )}
            </div>
          </div>
        ))}
      </div>
    </div>
  )
}
