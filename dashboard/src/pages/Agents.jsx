import { useState } from 'react'
import { api } from '../lib/api'
import { useApi } from '../hooks/useApi'

export default function Agents() {
  const { data: agents, loading, error, refetch } = useApi(api.getAgents)
  const [editing, setEditing] = useState(null)

  const handleSave = async (agentType, modelId) => {
    await api.updateAgentModel(agentType, { model_id: modelId })
    setEditing(null)
    refetch()
  }

  if (loading) return <p className="text-gray-400">Cargando agentes...</p>
  if (error) return <p className="text-red-400">Error: {error}</p>

  const MODELS = [
    'anthropic/claude-sonnet-4-20250514',
    'anthropic/claude-3-5-haiku-20241022',
    'openai/gpt-4o',
    'openai/gpt-4o-mini',
    'google/gemini-2.5-pro',
    'google/gemini-2.5-flash',
    'ollama/llama3',
    'ollama/codellama',
  ]

  const AGENT_INFO = {
    leader: { label: 'Agente Líder', desc: 'Orquesta tareas, planifica, asigna subtareas' },
    backend: { label: 'Agente Backend', desc: 'Genera código servidor, APIs, tests' },
    frontend: { label: 'Agente Frontend', desc: 'Genera componentes UI, estilos' },
    qa: { label: 'Agente QA', desc: 'Validación E2E con Playwright' },
    auditor: { label: 'Agente Auditor', desc: 'Code review, seguridad, convenciones' },
  }

  return (
    <div>
      <h2 className="text-2xl font-bold mb-6">Configuración de Agentes</h2>
      <div className="grid gap-4">
        {agents?.map((agent) => {
          const info = AGENT_INFO[agent.agent_type] || { label: agent.agent_type, desc: '' }
          const isEditing = editing === agent.agent_type

          return (
            <div key={agent.agent_type} className="p-4 bg-gray-900 rounded-lg border border-gray-800">
              <div className="flex items-start justify-between">
                <div>
                  <h3 className="font-medium">{info.label}</h3>
                  <p className="text-sm text-gray-400">{info.desc}</p>
                </div>
                <button
                  onClick={() => setEditing(isEditing ? null : agent.agent_type)}
                  className="text-xs px-2 py-1 bg-gray-800 hover:bg-gray-700 rounded transition-colors"
                >
                  {isEditing ? 'Cancelar' : 'Editar'}
                </button>
              </div>

              <div className="mt-3 flex gap-4 text-sm">
                <div>
                  <span className="text-gray-500">Modelo: </span>
                  {isEditing ? (
                    <select
                      defaultValue={agent.model_id}
                      onChange={(e) => handleSave(agent.agent_type, e.target.value)}
                      className="px-2 py-1 bg-gray-800 rounded border border-gray-700 text-sm"
                    >
                      {MODELS.map((m) => (
                        <option key={m} value={m}>{m}</option>
                      ))}
                    </select>
                  ) : (
                    <span className="text-brand-500 font-mono text-xs">{agent.model_id}</span>
                  )}
                </div>
                <div>
                  <span className="text-gray-500">Temp: </span>
                  <span>{agent.temperature}</span>
                </div>
                <div>
                  <span className="text-gray-500">Max tokens: </span>
                  <span>{agent.max_tokens.toLocaleString()}</span>
                </div>
              </div>
            </div>
          )
        })}
      </div>
    </div>
  )
}
