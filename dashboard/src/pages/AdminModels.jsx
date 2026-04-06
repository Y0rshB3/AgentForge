import { useState } from 'react'
import { api } from '../lib/api'
import { useApi } from '../hooks/useApi'

export default function AdminModels() {
  const { data: models, loading, refetch } = useApi(api.getModels)
  const [showForm, setShowForm] = useState(false)
  const [form, setForm] = useState({ provider: 'anthropic', model_id: '', display_name: '', max_context: 200000, cost_per_1m_tokens: 0 })

  const handleCreate = async (e) => {
    e.preventDefault()
    await api.createModel(form)
    setShowForm(false); setForm({ provider: 'anthropic', model_id: '', display_name: '', max_context: 200000, cost_per_1m_tokens: 0 })
    refetch()
  }

  if (loading) return <div className="flex items-center justify-center h-64"><div className="w-6 h-6 border-2 border-violet-500/30 border-t-violet-500 rounded-full animate-spin"></div></div>

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-xl font-bold text-white">Global Models</h2>
          <p className="text-sm text-gray-600 mt-0.5">Manage available LLM models for all users</p>
        </div>
        <button onClick={() => setShowForm(!showForm)} className="btn-glow">+ Add Model</button>
      </div>

      {showForm && (
        <form onSubmit={handleCreate} className="card p-5 grid grid-cols-5 gap-3 items-end">
          <div><label className="block text-xs text-gray-500 mb-1">Provider</label>
            <select value={form.provider} onChange={e => setForm({...form, provider: e.target.value})} className="input-dark">
              <option>anthropic</option><option>openai</option><option>google</option><option>ollama</option>
            </select></div>
          <div><label className="block text-xs text-gray-500 mb-1">Model ID</label>
            <input value={form.model_id} onChange={e => setForm({...form, model_id: e.target.value})} placeholder="provider/model-name" className="input-dark" /></div>
          <div><label className="block text-xs text-gray-500 mb-1">Display Name</label>
            <input value={form.display_name} onChange={e => setForm({...form, display_name: e.target.value})} placeholder="GPT-4o" className="input-dark" /></div>
          <div><label className="block text-xs text-gray-500 mb-1">Max Context</label>
            <input type="number" value={form.max_context} onChange={e => setForm({...form, max_context: +e.target.value})} className="input-dark" /></div>
          <button type="submit" className="btn-glow">Add</button>
        </form>
      )}

      <div className="card overflow-hidden">
        <table className="w-full text-sm">
          <thead><tr className="border-b border-white/[0.04]">
            <th className="text-left p-4 text-xs text-gray-500 uppercase">Model</th>
            <th className="text-left p-4 text-xs text-gray-500 uppercase">Provider</th>
            <th className="text-left p-4 text-xs text-gray-500 uppercase">Context</th>
            <th className="text-left p-4 text-xs text-gray-500 uppercase">Cost/1M tok</th>
            <th className="text-left p-4 text-xs text-gray-500 uppercase">Status</th>
            <th className="p-4"></th>
          </tr></thead>
          <tbody>
            {(models || []).map(m => (
              <tr key={m.id} className="border-b border-white/[0.02] hover:bg-white/[0.02]">
                <td className="p-4"><span className="font-medium text-gray-200">{m.display_name}</span><br/><span className="text-xs text-gray-600 font-mono">{m.model_id}</span></td>
                <td className="p-4 text-gray-400">{m.provider}</td>
                <td className="p-4 text-gray-400">{(m.max_context / 1000).toFixed(0)}k</td>
                <td className="p-4 text-gray-400">${m.cost_per_1m_tokens}</td>
                <td className="p-4"><span className={`badge ${m.is_active ? 'badge-success' : 'badge-error'}`}>{m.is_active ? 'Active' : 'Disabled'}</span></td>
                <td className="p-4 text-right">
                  <button onClick={async () => { await api.toggleModel(m.id); refetch() }} className="text-xs text-violet-400 mr-3">{m.is_active ? 'Disable' : 'Enable'}</button>
                  <button onClick={async () => { await api.deleteModel(m.id); refetch() }} className="text-xs text-red-400">Delete</button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  )
}
