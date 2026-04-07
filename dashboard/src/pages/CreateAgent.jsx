import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { api } from '../lib/api'

const CATEGORIES = ['code', 'research', 'testing', 'review', 'devops', 'security', 'documentation', 'custom']

const YAML_TEMPLATE = `name: my-custom-agent
display_name: My Custom Agent
description: A specialized agent for...
category: code
is_global: true
is_optional: true

# Model configuration
model_id: anthropic/claude-sonnet-4-20250514
temperature: 0.3
max_tokens: 4096

# Skills this agent can perform
skills:
  - name: code_generation
    description: Generate clean, production-ready code
  - name: refactoring
    description: Improve code structure and readability

# System prompt defines agent behavior
system_prompt: |
  You are a specialized agent that...
`

export default function CreateAgent() {
  const navigate = useNavigate()
  const [mode, setMode] = useState('form') // 'form' | 'yaml' | 'ai' | 'document'
  const [saved, setSaved] = useState(false)
  const [error, setError] = useState(null)
  const [generating, setGenerating] = useState(false)

  // Form mode
  const [form, setForm] = useState({
    name: '', display_name: '', description: '', category: 'code',
    system_prompt: '', model_id: '', temperature: '', max_tokens: '',
    is_global: false, is_optional: true,
    skills: [{ name: '', description: '' }],
  })

  // YAML mode
  const [yamlContent, setYamlContent] = useState(YAML_TEMPLATE)

  // AI mode
  const [aiPrompt, setAiPrompt] = useState('')

  // Document mode
  const [rawDocument, setRawDocument] = useState('')

  const set = (k, v) => setForm({ ...form, [k]: v })

  const addSkill = () => setForm({ ...form, skills: [...form.skills, { name: '', description: '' }] })
  const removeSkill = (i) => setForm({ ...form, skills: form.skills.filter((_, idx) => idx !== i) })
  const updateSkill = (i, field, val) => {
    const skills = [...form.skills]
    skills[i] = { ...skills[i], [field]: val }
    setForm({ ...form, skills })
  }

  const handleFormSubmit = async (e) => {
    e.preventDefault()
    setError(null)
    try {
      const data = {
        name: form.name.toLowerCase().replace(/\s+/g, '-'),
        display_name: form.display_name || form.name,
        description: form.description,
        category: form.category,
        system_prompt: form.system_prompt,
        skills: form.skills.filter(s => s.name.trim()),
        is_global: form.is_global,
        is_optional: form.is_optional,
        source: 'form',
      }
      if (form.model_id) data.model_id = form.model_id
      if (form.temperature) data.temperature = parseFloat(form.temperature)
      if (form.max_tokens) data.max_tokens = parseInt(form.max_tokens)
      await api.createAgentDef(data)
      setSaved(true)
      setTimeout(() => navigate('/agents'), 1500)
    } catch (e) {
      setError(e.message)
    }
  }

  const handleYamlSubmit = async () => {
    setError(null)
    try {
      await api.createAgentFromYaml(yamlContent)
      setSaved(true)
      setTimeout(() => navigate('/agents'), 1500)
    } catch (e) {
      setError(e.message)
    }
  }

  const handleAiSubmit = async () => {
    if (!aiPrompt.trim()) return
    setError(null)
    setGenerating(true)
    try {
      await api.createAgentFromAi(aiPrompt)
      setSaved(true)
      setTimeout(() => navigate('/agents'), 1500)
    } catch (e) {
      setError(e.message)
    } finally {
      setGenerating(false)
    }
  }

  const handleDocumentSubmit = async () => {
    if (!rawDocument.trim()) return
    setError(null)
    setGenerating(true)
    try {
      await api.createAgentFromDocument(rawDocument)
      setSaved(true)
      setTimeout(() => navigate('/agents'), 1500)
    } catch (e) {
      setError(e.message)
    } finally {
      setGenerating(false)
    }
  }

  return (
    <div className="space-y-6 max-w-4xl">
      <div className="flex items-center justify-between">
        <h2 className="text-xl font-bold text-white">Create Agent</h2>
        <div className="flex gap-1 p-1 bg-white/[0.02] border border-white/[0.06] rounded-xl">
          {[
            { id: 'form', label: 'Form' },
            { id: 'yaml', label: 'YAML' },
            { id: 'ai', label: '🧠 AI Assist' },
            { id: 'document', label: '📄 Raw Doc' },
          ].map(m => (
            <button key={m.id} onClick={() => setMode(m.id)}
              className={`px-4 py-1.5 text-xs rounded-lg font-medium transition-all ${mode === m.id ? 'bg-violet-500/10 text-violet-400 border border-violet-500/15' : 'text-gray-500 border border-transparent'}`}>
              {m.label}
            </button>
          ))}
        </div>
      </div>

      {error && (
        <div className="card p-4 border-red-500/20 bg-red-500/5">
          <p className="text-xs text-red-400">{error}</p>
        </div>
      )}

      {mode === 'form' ? (
        <form onSubmit={handleFormSubmit} className="space-y-6">
          <div className="card p-6 space-y-5">
            <h3 className="font-semibold text-white text-sm uppercase tracking-wider">Identity</h3>
            <div className="grid grid-cols-2 gap-4">
              <div>
                <label className="block text-xs font-medium text-gray-500 mb-1.5">Agent Name *</label>
                <input value={form.name} onChange={e => set('name', e.target.value)} required placeholder="security-scanner" className="input-dark" />
                <p className="text-[10px] text-gray-700 mt-1">Lowercase, no spaces. Used as identifier.</p>
              </div>
              <div>
                <label className="block text-xs font-medium text-gray-500 mb-1.5">Display Name</label>
                <input value={form.display_name} onChange={e => set('display_name', e.target.value)} placeholder="Security Scanner" className="input-dark" />
              </div>
              <div>
                <label className="block text-xs font-medium text-gray-500 mb-1.5">Category *</label>
                <select value={form.category} onChange={e => set('category', e.target.value)} className="input-dark">
                  {CATEGORIES.map(c => <option key={c} value={c}>{c.charAt(0).toUpperCase() + c.slice(1)}</option>)}
                </select>
              </div>
              <div>
                <label className="block text-xs font-medium text-gray-500 mb-1.5">Model</label>
                <input value={form.model_id} onChange={e => set('model_id', e.target.value)} placeholder="anthropic/claude-sonnet-4-20250514" className="input-dark" />
              </div>
            </div>
            <div>
              <label className="block text-xs font-medium text-gray-500 mb-1.5">Description</label>
              <textarea value={form.description} onChange={e => set('description', e.target.value)}
                placeholder="What does this agent do?" rows={2} className="input-dark resize-none" />
            </div>
            <div className="grid grid-cols-2 gap-4">
              <div>
                <label className="block text-xs font-medium text-gray-500 mb-1.5">Temperature</label>
                <input type="number" step="0.1" min="0" max="2" value={form.temperature} onChange={e => set('temperature', e.target.value)} placeholder="0.3" className="input-dark" />
              </div>
              <div>
                <label className="block text-xs font-medium text-gray-500 mb-1.5">Max Tokens</label>
                <input type="number" value={form.max_tokens} onChange={e => set('max_tokens', e.target.value)} placeholder="4096" className="input-dark" />
              </div>
            </div>
            <div className="flex gap-6">
              <label className="flex items-center gap-2 cursor-pointer">
                <input type="checkbox" checked={form.is_global} onChange={e => set('is_global', e.target.checked)}
                  className="w-4 h-4 rounded bg-white/5 border-white/10 text-violet-500 focus:ring-violet-500/25" />
                <span className="text-xs text-gray-400">Global <span className="text-gray-600">(reusable across projects)</span></span>
              </label>
              <label className="flex items-center gap-2 cursor-pointer">
                <input type="checkbox" checked={form.is_optional} onChange={e => set('is_optional', e.target.checked)}
                  className="w-4 h-4 rounded bg-white/5 border-white/10 text-violet-500 focus:ring-violet-500/25" />
                <span className="text-xs text-gray-400">Optional <span className="text-gray-600">(can be disabled per project)</span></span>
              </label>
            </div>
          </div>

          {/* Skills */}
          <div className="card p-6 space-y-4">
            <div className="flex items-center justify-between">
              <h3 className="font-semibold text-white text-sm uppercase tracking-wider">Skills</h3>
              <button type="button" onClick={addSkill} className="text-xs text-violet-400 hover:text-violet-300">+ Add Skill</button>
            </div>
            {form.skills.map((skill, i) => (
              <div key={i} className="flex gap-3 items-start">
                <div className="flex-1 grid grid-cols-2 gap-3">
                  <input value={skill.name} onChange={e => updateSkill(i, 'name', e.target.value)}
                    placeholder="code_generation" className="input-dark text-sm" />
                  <input value={skill.description} onChange={e => updateSkill(i, 'description', e.target.value)}
                    placeholder="Generate clean production code" className="input-dark text-sm" />
                </div>
                {form.skills.length > 1 && (
                  <button type="button" onClick={() => removeSkill(i)} className="text-xs text-red-400 hover:text-red-300 mt-3">Remove</button>
                )}
              </div>
            ))}
          </div>

          {/* System Prompt */}
          <div className="card p-6 space-y-4">
            <h3 className="font-semibold text-white text-sm uppercase tracking-wider">System Prompt</h3>
            <textarea value={form.system_prompt} onChange={e => set('system_prompt', e.target.value)}
              placeholder="You are a specialized agent that..." rows={10}
              className="input-dark resize-none font-mono text-xs leading-relaxed" />
          </div>

          <div className="flex gap-3">
            <button type="submit" className="btn-glow">Create Agent</button>
            {saved && <span className="text-emerald-400 text-sm self-center">Agent created!</span>}
          </div>
        </form>
      ) : mode === 'yaml' ? (
        <div className="space-y-6">
          <div className="card p-6 space-y-4">
            <div className="flex items-center justify-between">
              <h3 className="font-semibold text-white text-sm uppercase tracking-wider">Agent Definition (YAML)</h3>
              <span className="text-[10px] text-gray-600">Similar to claude.md / agents.md</span>
            </div>
            <textarea value={yamlContent} onChange={e => setYamlContent(e.target.value)}
              rows={25} spellCheck={false}
              className="w-full px-4 py-3 bg-[#0d0d14] border border-white/[0.08] rounded-xl text-xs text-gray-300 placeholder-gray-600 focus:outline-none focus:ring-2 focus:ring-violet-500/25 resize-none font-mono leading-relaxed" />
          </div>
          <div className="flex gap-3">
            <button onClick={handleYamlSubmit} className="btn-glow">Create from YAML</button>
            {saved && <span className="text-emerald-400 text-sm self-center">Agent created!</span>}
          </div>
        </div>

      ) : mode === 'ai' ? (
        <div className="space-y-6">
          <div className="card p-6 space-y-4">
            <h3 className="font-semibold text-white text-sm uppercase tracking-wider">AI Agent Generator</h3>
            <p className="text-xs text-gray-500">Describe what you need and the AI will generate the complete agent definition — name, skills, system prompt, and configuration.</p>
            <textarea value={aiPrompt} onChange={e => setAiPrompt(e.target.value)}
              rows={6} placeholder={"Examples:\n• Necesito un agente que revise seguridad OWASP en mi código\n• Un agente de documentación que genere READMEs y ADRs\n• Un agente DevOps que cree Dockerfiles y pipelines CI/CD\n• Un agente que haga code review enfocado en performance"}
              className="input-dark resize-none" />
          </div>
          <div className="flex gap-3">
            <button onClick={handleAiSubmit} disabled={generating || !aiPrompt.trim()}
              className="px-5 py-3 bg-gradient-to-r from-cyan-600 to-violet-600 text-white rounded-xl font-medium text-sm shadow-lg shadow-cyan-500/15 hover:shadow-cyan-500/25 transition-all disabled:opacity-50 flex items-center gap-2">
              {generating ? (
                <><span className="w-3.5 h-3.5 border-2 border-white/30 border-t-white rounded-full animate-spin"></span> Generating...</>
              ) : (
                <><span>🧠</span> Generate Agent</>
              )}
            </button>
            {saved && <span className="text-emerald-400 text-sm self-center">Agent created!</span>}
          </div>
        </div>

      ) : (
        <div className="space-y-6">
          <div className="card p-6 space-y-4">
            <div className="flex items-center justify-between">
              <h3 className="font-semibold text-white text-sm uppercase tracking-wider">Raw Document</h3>
              <span className="text-[10px] text-gray-600">Paste any .md, .txt, or raw text — AI will parse it</span>
            </div>
            <p className="text-xs text-gray-500">Paste a document that describes an agent (markdown, plain text, YAML, or any format). The AI will extract the agent definition automatically.</p>
            <textarea value={rawDocument} onChange={e => setRawDocument(e.target.value)}
              rows={20} spellCheck={false}
              placeholder={"# Security Auditor Agent\n\nThis agent specializes in reviewing code for security vulnerabilities.\n\n## Skills\n- OWASP Top 10 scanning\n- Dependency vulnerability check\n- Secrets detection in code\n\n## Behavior\nYou are a security expert that reviews code changes...\n\n## Configuration\n- Model: claude-sonnet-4\n- Temperature: 0.1\n- Focus: security, compliance"}
              className="w-full px-4 py-3 bg-[#0d0d14] border border-white/[0.08] rounded-xl text-xs text-gray-300 placeholder-gray-600 focus:outline-none focus:ring-2 focus:ring-violet-500/25 resize-none font-mono leading-relaxed" />
          </div>
          <div className="flex gap-3">
            <button onClick={handleDocumentSubmit} disabled={generating || !rawDocument.trim()}
              className="btn-glow flex items-center gap-2 disabled:opacity-50">
              {generating ? (
                <><span className="w-3.5 h-3.5 border-2 border-white/30 border-t-white rounded-full animate-spin"></span> Parsing...</>
              ) : (
                <><span>📄</span> Create from Document</>
              )}
            </button>
            {saved && <span className="text-emerald-400 text-sm self-center">Agent created!</span>}
          </div>
        </div>
      )}
    </div>
  )
}
