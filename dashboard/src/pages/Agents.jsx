import { useState } from 'react'
import { api } from '../lib/api'
import { useApi } from '../hooks/useApi'

const META = {
  leader:   { icon: '👑', desc: 'Orchestrates tasks, plans, assigns', color: 'from-violet-500/10 to-violet-500/5' },
  backend:  { icon: '⚙️', desc: 'Server code, APIs, DB, tests', color: 'from-blue-500/10 to-blue-500/5' },
  frontend: { icon: '🎨', desc: 'UI components, styles, a11y', color: 'from-pink-500/10 to-pink-500/5' },
  qa:       { icon: '🧪', desc: 'E2E, Playwright, visual regression', color: 'from-amber-500/10 to-amber-500/5' },
  auditor:  { icon: '🛡️', desc: 'Code review, SAST, security', color: 'from-emerald-500/10 to-emerald-500/5' },
}
const MODELS = ['anthropic/claude-sonnet-4-20250514','anthropic/claude-3-5-haiku-20241022','openai/gpt-4o','openai/gpt-4o-mini','google/gemini-2.5-pro','ollama/llama3']

export default function Agents() {
  const { data: agents, loading, refetch } = useApi(api.getAgents)
  const [editing, setEditing] = useState(null)

  const handleSave = async (type, model) => { await api.updateAgentModel(type, { model_id: model }); setEditing(null); refetch() }

  if (loading) return <div className="flex items-center justify-center h-64"><div className="w-6 h-6 border-2 border-violet-500/30 border-t-violet-500 rounded-full animate-spin"></div></div>

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-xl font-bold text-white">Agents Configuration</h2>
        <p className="text-sm text-gray-600 mt-0.5">Configure LLM models per agent</p>
      </div>
      <div className="grid grid-cols-2 gap-4">
        {agents?.map(a => {
          const m = META[a.agent_type] || { icon: '🤖', desc: 'Custom agent', color: 'from-gray-500/10 to-gray-500/5' }
          return (
            <div key={a.agent_type} className="card-glow p-5">
              <div className="flex items-start justify-between">
                <div className="flex items-center gap-3">
                  <div className={`w-12 h-12 rounded-xl bg-gradient-to-br ${m.color} border border-white/[0.04] flex items-center justify-center text-xl`}>{m.icon}</div>
                  <div>
                    <h3 className="font-semibold text-white capitalize">{a.agent_type}</h3>
                    <p className="text-xs text-gray-600 mt-0.5">{m.desc}</p>
                  </div>
                </div>
                <button onClick={() => setEditing(editing === a.agent_type ? null : a.agent_type)}
                  className="px-3 py-1.5 text-xs font-medium text-violet-400 bg-violet-500/10 hover:bg-violet-500/20 border border-violet-500/15 rounded-lg transition-colors">
                  {editing === a.agent_type ? 'Cancel' : 'Edit'}
                </button>
              </div>
              <div className="mt-4 grid grid-cols-3 gap-3">
                <div className="p-3 rounded-xl bg-white/[0.02] border border-white/[0.04]">
                  <p className="text-[10px] text-gray-600 font-medium uppercase tracking-wider">Model</p>
                  {editing === a.agent_type ? (
                    <select defaultValue={a.model_id} onChange={e => handleSave(a.agent_type, e.target.value)}
                      className="mt-1 w-full text-xs bg-[#0a0a0f] border border-white/[0.08] rounded-lg px-2 py-1.5 text-gray-300 focus:outline-none focus:ring-1 focus:ring-violet-500/30">
                      {MODELS.map(m => <option key={m} value={m}>{m.split('/').pop()}</option>)}
                    </select>
                  ) : <p className="text-xs font-mono text-violet-400 mt-1">{a.model_id.split('/').pop()}</p>}
                </div>
                <div className="p-3 rounded-xl bg-white/[0.02] border border-white/[0.04]">
                  <p className="text-[10px] text-gray-600 font-medium uppercase tracking-wider">Temp</p>
                  <p className="text-sm font-semibold text-gray-300 mt-1">{a.temperature}</p>
                </div>
                <div className="p-3 rounded-xl bg-white/[0.02] border border-white/[0.04]">
                  <p className="text-[10px] text-gray-600 font-medium uppercase tracking-wider">Max Tokens</p>
                  <p className="text-sm font-semibold text-gray-300 mt-1">{a.max_tokens.toLocaleString()}</p>
                </div>
              </div>
            </div>
          )
        })}
      </div>
    </div>
  )
}
