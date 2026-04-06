import { useState } from 'react'
import { api } from '../lib/api'
import { useApi } from '../hooks/useApi'

export default function UserKeys() {
  const { data: keys, loading, refetch } = useApi(api.getMyKeys)
  const [form, setForm] = useState({ provider: 'anthropic', key: '', label: '' })
  const [showForm, setShowForm] = useState(false)
  const [testing, setTesting] = useState(null)

  const handleAdd = async (e) => {
    e.preventDefault()
    await api.addKey(form)
    setShowForm(false); setForm({ provider: 'anthropic', key: '', label: '' }); refetch()
  }

  const handleTest = async (id) => {
    setTesting(id)
    const result = await api.testKey(id)
    alert(result.status === 'ok' ? 'Key is valid!' : `Error: ${result.message}`)
    setTesting(null)
  }

  if (loading) return <div className="flex items-center justify-center h-64"><div className="w-6 h-6 border-2 border-violet-500/30 border-t-violet-500 rounded-full animate-spin"></div></div>

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-xl font-bold text-white">My API Keys</h2>
          <p className="text-sm text-gray-600">Connect your own LLM provider keys</p>
        </div>
        <button onClick={() => setShowForm(!showForm)} className="btn-glow">+ Add Key</button>
      </div>

      {showForm && (
        <form onSubmit={handleAdd} className="card p-5 grid grid-cols-4 gap-3 items-end">
          <div><label className="block text-xs text-gray-500 mb-1">Provider</label>
            <select value={form.provider} onChange={e => setForm({...form, provider: e.target.value})} className="input-dark">
              <option value="anthropic">Anthropic</option>
              <option value="openai">OpenAI</option>
              <option value="google">Google</option>
            </select></div>
          <div><label className="block text-xs text-gray-500 mb-1">Label</label>
            <input value={form.label} onChange={e => setForm({...form, label: e.target.value})} placeholder="My OpenAI key" className="input-dark" /></div>
          <div><label className="block text-xs text-gray-500 mb-1">API Key</label>
            <input type="password" value={form.key} onChange={e => setForm({...form, key: e.target.value})} placeholder="sk-..." className="input-dark" /></div>
          <button type="submit" className="btn-glow">Save</button>
        </form>
      )}

      <div className="grid gap-3">
        {(keys || []).map(k => (
          <div key={k.id} className="card-glow p-5 flex items-center justify-between">
            <div className="flex items-center gap-4">
              <div className="w-10 h-10 rounded-xl bg-violet-500/10 flex items-center justify-center text-lg">🔑</div>
              <div>
                <h3 className="font-medium text-white">{k.label}</h3>
                <p className="text-xs text-gray-600 font-mono mt-0.5">{k.key_preview}</p>
              </div>
            </div>
            <div className="flex items-center gap-3">
              <span className="badge badge-info">{k.provider}</span>
              <span className={`badge ${k.is_active ? 'badge-success' : 'badge-error'}`}>{k.is_active ? 'Active' : 'Inactive'}</span>
              <button onClick={() => handleTest(k.id)} disabled={testing === k.id}
                className="text-xs text-violet-400 hover:text-violet-300">{testing === k.id ? 'Testing...' : 'Test'}</button>
              <button onClick={async () => { await api.deleteKey(k.id); refetch() }} className="text-xs text-red-400">Delete</button>
            </div>
          </div>
        ))}
        {(keys || []).length === 0 && (
          <div className="card p-12 text-center">
            <div className="text-4xl mb-3 opacity-30">🔑</div>
            <p className="text-gray-500">No API keys added yet</p>
            <p className="text-xs text-gray-700 mt-1">Add your own keys to use AgentForge with your LLM accounts</p>
          </div>
        )}
      </div>
    </div>
  )
}
