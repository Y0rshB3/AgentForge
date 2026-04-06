import { useState } from 'react'
import { api } from '../lib/api'
import { useApi } from '../hooks/useApi'

export default function Todos() {
  const { data: todos, loading, refetch } = useApi(api.getTodos)
  const [title, setTitle] = useState('')

  const handleCreate = async () => {
    if (!title.trim()) return
    await api.createTodo({ title })
    setTitle(''); refetch()
  }

  const toggle = async (id, completed) => {
    await api.updateTodo(id, { completed: !completed })
    refetch()
  }

  if (loading) return <div className="flex items-center justify-center h-64"><div className="w-6 h-6 border-2 border-violet-500/30 border-t-violet-500 rounded-full animate-spin"></div></div>

  const pending = (todos || []).filter(t => !t.completed)
  const done = (todos || []).filter(t => t.completed)

  return (
    <div className="space-y-6">
      <h2 className="text-xl font-bold text-white">To Do</h2>

      <div className="flex gap-3">
        <input value={title} onChange={e => setTitle(e.target.value)} onKeyDown={e => e.key === 'Enter' && handleCreate()}
          placeholder="Add a task..." className="input-dark flex-1" />
        <button onClick={handleCreate} className="btn-glow">Add</button>
      </div>

      <div className="space-y-2">
        {pending.map(t => (
          <div key={t.id} className="card-glow p-4 flex items-center justify-between">
            <div className="flex items-center gap-3">
              <button onClick={() => toggle(t.id, t.completed)} className="w-5 h-5 rounded-md border border-white/10 hover:border-violet-500/50 transition-colors"></button>
              <span className="text-sm text-gray-300">{t.title}</span>
            </div>
            <div className="flex items-center gap-2">
              <span className="badge badge-neutral">{t.priority}</span>
              <button onClick={async () => { await api.deleteTodo(t.id); refetch() }} className="text-xs text-red-400/60 hover:text-red-400">✕</button>
            </div>
          </div>
        ))}
      </div>

      {done.length > 0 && (
        <>
          <p className="text-xs text-gray-600 uppercase tracking-wider">Completed ({done.length})</p>
          <div className="space-y-2 opacity-60">
            {done.map(t => (
              <div key={t.id} className="card p-4 flex items-center justify-between">
                <div className="flex items-center gap-3">
                  <button onClick={() => toggle(t.id, t.completed)} className="w-5 h-5 rounded-md bg-violet-500/20 border border-violet-500/30 flex items-center justify-center text-[10px] text-violet-400">✓</button>
                  <span className="text-sm text-gray-500 line-through">{t.title}</span>
                </div>
                <button onClick={async () => { await api.deleteTodo(t.id); refetch() }} className="text-xs text-red-400/40">✕</button>
              </div>
            ))}
          </div>
        </>
      )}
    </div>
  )
}
