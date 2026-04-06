import { useState } from 'react'
import { api } from '../lib/api'
import { useApi } from '../hooks/useApi'

export default function CreateAgent() {
  const { data: models } = useApi(api.getModels)
  const [form, setForm] = useState({ name: '', category: 'code', model: '', description: '', system_prompt: '' })
  const [saved, setSaved] = useState(false)

  const set = (k, v) => setForm({ ...form, [k]: v })

  const handleSubmit = async (e) => {
    e.preventDefault()
    await api.createAgent({ name: form.name, module: 'custom', class_name: 'CustomAgent', model: form.model, description: form.description })
    setSaved(true)
    setTimeout(() => setSaved(false), 3000)
  }

  const categories = ['code', 'research', 'testing', 'review', 'devops', 'documentation', 'custom']

  return (
    <div className="space-y-6 max-w-4xl">
      <h2 className="text-xl font-bold text-white">Create Agent</h2>

      <form onSubmit={handleSubmit} className="space-y-6">
        <div className="card p-6 space-y-5">
          <h3 className="font-semibold text-white text-sm uppercase tracking-wider">Basic Configuration</h3>

          <div>
            <label className="block text-xs font-medium text-gray-500 mb-1.5">Agent Name *</label>
            <input value={form.name} onChange={e => set('name', e.target.value)} required placeholder="my-custom-agent" className="input-dark" />
          </div>

          <div className="grid grid-cols-3 gap-4">
            <div>
              <label className="block text-xs font-medium text-gray-500 mb-1.5">Category *</label>
              <select value={form.category} onChange={e => set('category', e.target.value)} className="input-dark">
                {categories.map(c => <option key={c} value={c}>{c}</option>)}
              </select>
            </div>
            <div>
              <label className="block text-xs font-medium text-gray-500 mb-1.5">Base Model *</label>
              <select value={form.model} onChange={e => set('model', e.target.value)} className="input-dark">
                <option value="">Select model...</option>
                {(models || []).filter(m => m.is_active).map(m => (
                  <option key={m.id} value={m.model_id}>{m.display_name}</option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-xs font-medium text-gray-500 mb-1.5">Agent Type</label>
              <select className="input-dark">
                <option value="specialized">Specialized</option>
                <option value="general">General Purpose</option>
              </select>
            </div>
          </div>

          <div>
            <label className="block text-xs font-medium text-gray-500 mb-1.5">Description</label>
            <textarea value={form.description} onChange={e => set('description', e.target.value)}
              placeholder="Describe what this agent does..." rows={3} className="input-dark resize-none" />
          </div>
        </div>

        <div className="card p-6 space-y-5">
          <h3 className="font-semibold text-white text-sm uppercase tracking-wider">System Prompt</h3>
          <textarea value={form.system_prompt} onChange={e => set('system_prompt', e.target.value)}
            placeholder="You are a specialized agent that..." rows={8}
            className="input-dark resize-none font-mono text-xs leading-relaxed" />
        </div>

        <div className="flex gap-3">
          <button type="submit" className="btn-glow">Create Agent</button>
          {saved && <span className="text-emerald-400 text-sm self-center">Agent created!</span>}
        </div>
      </form>
    </div>
  )
}
