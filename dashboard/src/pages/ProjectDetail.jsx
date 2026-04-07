import { useState, useEffect } from 'react'
import { useParams, useNavigate } from 'react-router-dom'
import { api } from '../lib/api'

const TABS = ['Overview', 'Tasks', 'Repos', 'Docs', 'Team']

export default function ProjectDetail() {
  const { id } = useParams()
  const navigate = useNavigate()
  const [tab, setTab] = useState('Overview')
  const [project, setProject] = useState(null)
  const [repos, setRepos] = useState([])
  const [tasks, setTasks] = useState([])
  const [notes, setNotes] = useState([])
  const [projectAgents, setProjectAgents] = useState([])
  const [availableAgents, setAvailableAgents] = useState([])
  const [loading, setLoading] = useState(true)
  const [scanningRepo, setScanningRepo] = useState(null) // repo id being scanned
  const [scanResult, setScanResult] = useState(null)

  // Repo form
  const [showRepoForm, setShowRepoForm] = useState(false)
  const [repoForm, setRepoForm] = useState({ name: '', repo_url: '', git_platform: 'github', connection_type: 'local', local_path: '', description: '' })

  // Note form
  const [showNoteForm, setShowNoteForm] = useState(false)
  const [noteForm, setNoteForm] = useState({ title: '', content: '' })

  // Agent form
  const [showAgentForm, setShowAgentForm] = useState(false)
  const [agentFormMode, setAgentFormMode] = useState('manual') // manual | ai | document
  const [agentForm, setAgentForm] = useState({ agent_type: '', role: 'sub_agent', model_id: '', temperature: '', max_tokens: '' })
  const [aiAgentPrompt, setAiAgentPrompt] = useState('')
  const [rawAgentDoc, setRawAgentDoc] = useState('')
  const [agentCreating, setAgentCreating] = useState(false)
  const [autoGenerating, setAutoGenerating] = useState(false)
  const [autoResult, setAutoResult] = useState(null)

  useEffect(() => {
    loadProject()
  }, [id])

  const loadProject = async () => {
    setLoading(true)
    try {
      const results = await Promise.allSettled([
        api.getProject(id),
        api.getRepos(id),
        api.getTasks({ project_id: id }),
        api.getNotes(id),
        api.getProjectAgents(id),
        api.getAvailableAgents(id),
      ])
      const val = (i, fallback = []) => results[i].status === 'fulfilled' ? results[i].value : fallback
      setProject(val(0, null))
      setRepos(val(1))
      const t = val(2)
      setTasks(Array.isArray(t) ? t : t?.items || [])
      setNotes(val(3))
      setProjectAgents(val(4))
      setAvailableAgents(val(5))
    } catch (e) {
      console.error('Failed to load project:', e)
    } finally {
      setLoading(false)
    }
  }

  const handleAddRepo = async (e) => {
    e.preventDefault()
    await api.createRepo({ ...repoForm, project_id: id })
    setShowRepoForm(false)
    setRepoForm({ name: '', repo_url: '', git_platform: 'github', connection_type: 'local', local_path: '', description: '' })
    const r = await api.getRepos(id)
    setRepos(r)
  }

  const handleDeleteRepo = async (repoId) => {
    if (!confirm('Delete this repository?')) return
    await api.deleteRepo(repoId)
    setRepos(repos.filter(r => r.id !== repoId))
  }

  const handleScanRepo = async (repoId) => {
    setScanningRepo(repoId)
    setScanResult(null)
    try {
      const result = await api.scanRepo(repoId)
      setScanResult({ id: repoId, success: true, message: result.message || 'Scan started in background' })
      // Refresh repos after a delay to pick up indexed status
      setTimeout(async () => {
        const r = await api.getRepos(id)
        setRepos(r)
      }, 3000)
    } catch (e) {
      setScanResult({ id: repoId, success: false, message: e.message })
    } finally {
      setScanningRepo(null)
    }
  }

  const handleAddNote = async (e) => {
    e.preventDefault()
    await api.createNote({ ...noteForm, project_id: id })
    setShowNoteForm(false)
    setNoteForm({ title: '', content: '' })
    const n = await api.getNotes(id)
    setNotes(n)
  }

  const handleDeleteNote = async (noteId) => {
    await api.deleteNote(noteId)
    setNotes(notes.filter(n => n.id !== noteId))
  }

  const handleAddAgent = async (e) => {
    e.preventDefault()
    const data = { agent_type: agentForm.agent_type, role: agentForm.role }
    if (agentForm.model_id) data.model_id = agentForm.model_id
    if (agentForm.temperature) data.temperature = parseFloat(agentForm.temperature)
    if (agentForm.max_tokens) data.max_tokens = parseInt(agentForm.max_tokens)
    await api.addProjectAgent(id, data)
    setShowAgentForm(false)
    setAgentForm({ agent_type: '', role: 'sub_agent', model_id: '', temperature: '', max_tokens: '' })
    const pa = await api.getProjectAgents(id)
    setProjectAgents(pa)
  }

  const handleAiCreateAgent = async () => {
    if (!aiAgentPrompt.trim()) return
    setAgentCreating(true)
    try {
      const created = await api.createAgentFromAi(aiAgentPrompt)
      // Asignar al proyecto automáticamente
      await api.addProjectAgent(id, { agent_type: created.name, role: 'sub_agent' })
      setShowAgentForm(false)
      setAiAgentPrompt('')
      const pa = await api.getProjectAgents(id)
      setProjectAgents(pa)
    } catch (e) {
      alert('Error: ' + e.message)
    } finally {
      setAgentCreating(false)
    }
  }

  const handleDocCreateAgent = async () => {
    if (!rawAgentDoc.trim()) return
    setAgentCreating(true)
    try {
      const created = await api.createAgentFromDocument(rawAgentDoc)
      await api.addProjectAgent(id, { agent_type: created.name, role: 'sub_agent' })
      setShowAgentForm(false)
      setRawAgentDoc('')
      const pa = await api.getProjectAgents(id)
      setProjectAgents(pa)
    } catch (e) {
      alert('Error: ' + e.message)
    } finally {
      setAgentCreating(false)
    }
  }

  const handleToggleAgent = async (agent) => {
    await api.updateProjectAgent(id, agent.id, { is_active: !agent.is_active })
    setProjectAgents(projectAgents.map(a => a.id === agent.id ? { ...a, is_active: !a.is_active } : a))
  }

  const handleRemoveAgent = async (agentId) => {
    if (!confirm('Remove this agent from the project?')) return
    await api.removeProjectAgent(id, agentId)
    setProjectAgents(projectAgents.filter(a => a.id !== agentId))
  }

  const handlePromoteLeader = async (agent) => {
    await api.updateProjectAgent(id, agent.id, { role: 'leader' })
    setProjectAgents(projectAgents.map(a => ({
      ...a,
      role: a.id === agent.id ? 'leader' : (a.role === 'leader' ? 'sub_agent' : a.role)
    })))
  }

  const handleAutoGenerate = async () => {
    setAutoGenerating(true)
    setAutoResult(null)
    try {
      const result = await api.autoGenerateTeam(id)
      setAutoResult(result)
      const pa = await api.getProjectAgents(id)
      setProjectAgents(pa)
    } catch (e) {
      setAutoResult({ error: e.message })
    } finally {
      setAutoGenerating(false)
    }
  }

  const handleToggleGlobal = async (agent) => {
    await api.toggleProjectAgentGlobal(id, agent.id)
    setProjectAgents(projectAgents.map(a => a.id === agent.id ? { ...a, is_global: !a.is_global } : a))
  }

  if (loading) return (
    <div className="flex items-center justify-center h-64">
      <div className="w-6 h-6 border-2 border-violet-500/30 border-t-violet-500 rounded-full animate-spin"></div>
    </div>
  )

  if (!project) return (
    <div className="text-center py-20">
      <div className="text-5xl mb-4 opacity-20">404</div>
      <p className="text-gray-500">Project not found</p>
      <button onClick={() => navigate('/projects')} className="mt-4 text-sm text-violet-400 hover:text-violet-300">Back to Projects</button>
    </div>
  )

  const completedTasks = tasks.filter(t => t.status === 'completed').length
  const activeTasks = tasks.filter(t => t.status === 'in_progress').length

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-center gap-4">
        <button onClick={() => navigate('/projects')} className="text-gray-600 hover:text-gray-300 transition-colors">
          <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M15 19l-7-7 7-7" />
          </svg>
        </button>
        <div className="flex-1">
          <h2 className="text-xl font-bold text-white">{project.name}</h2>
          {project.description && <p className="text-sm text-violet-400 mt-0.5">{project.description}</p>}
        </div>
        <span className="badge badge-info">Active</span>
      </div>

      {/* Tabs */}
      <div className="flex gap-1 p-1 bg-white/[0.02] border border-white/[0.06] rounded-xl w-fit">
        {TABS.map(t => (
          <button key={t} onClick={() => setTab(t)}
            className={`px-4 py-2 text-sm rounded-lg font-medium transition-all ${
              tab === t
                ? 'bg-violet-500/10 text-violet-400 border border-violet-500/15'
                : 'text-gray-500 hover:text-gray-300 border border-transparent'
            }`}>
            {t === 'Overview' && '📊 '}
            {t === 'Tasks' && '🎯 '}
            {t === 'Repos' && '📁 '}
            {t === 'Docs' && '📝 '}
            {t === 'Team' && '🤖 '}
            {t}
            {t === 'Tasks' && tasks.length > 0 && <span className="ml-1.5 text-xs opacity-60">{tasks.length}</span>}
            {t === 'Repos' && repos.length > 0 && <span className="ml-1.5 text-xs opacity-60">{repos.length}</span>}
            {t === 'Team' && projectAgents.length > 0 && <span className="ml-1.5 text-xs opacity-60">{projectAgents.length}</span>}
          </button>
        ))}
      </div>

      {/* Tab Content */}
      {tab === 'Overview' && (
        <div className="grid grid-cols-3 gap-4">
          {/* Stats cards */}
          <div className="card-glow p-5">
            <div className="flex items-center justify-between mb-3">
              <span className="text-xs text-gray-500 uppercase tracking-wider">Repositories</span>
              <span className="text-2xl font-bold text-white">{repos.length}</span>
            </div>
            <div className="flex gap-2">
              <span className="badge badge-info text-[10px]">{repos.filter(r => r.connection_type === 'https').length} HTTPS</span>
              <span className="badge badge-warning text-[10px]">{repos.filter(r => r.connection_type === 'ssh').length} SSH</span>
              <span className="badge badge-success text-[10px]">{repos.filter(r => r.connection_type === 'local').length} Local</span>
            </div>
          </div>

          <div className="card-glow p-5">
            <div className="flex items-center justify-between mb-3">
              <span className="text-xs text-gray-500 uppercase tracking-wider">Tasks</span>
              <span className="text-2xl font-bold text-white">{tasks.length}</span>
            </div>
            <div className="flex gap-2">
              <span className="badge badge-success text-[10px]">{completedTasks} done</span>
              <span className="badge badge-warning text-[10px]">{activeTasks} active</span>
            </div>
          </div>

          <div className="card-glow p-5">
            <div className="flex items-center justify-between mb-3">
              <span className="text-xs text-gray-500 uppercase tracking-wider">RAG Index</span>
              <span className="text-2xl font-bold text-white">{repos.filter(r => r.rag_indexed).length}/{repos.length}</span>
            </div>
            <div className="h-2 bg-white/[0.04] rounded-full overflow-hidden">
              <div className="h-full bg-gradient-to-r from-violet-500 to-cyan-500 rounded-full transition-all"
                style={{ width: repos.length ? `${(repos.filter(r => r.rag_indexed).length / repos.length) * 100}%` : '0%' }}></div>
            </div>
          </div>

          {/* Recent activity */}
          <div className="col-span-3 card p-5">
            <h3 className="text-sm font-semibold text-white mb-4">Recent Activity</h3>
            {tasks.length === 0 && notes.length === 0 ? (
              <p className="text-xs text-gray-600 text-center py-6">No activity yet</p>
            ) : (
              <div className="space-y-3">
                {tasks.slice(0, 5).map(t => (
                  <div key={t.id} className="flex items-center gap-3 text-sm">
                    <span className={`w-2 h-2 rounded-full ${t.status === 'completed' ? 'bg-emerald-500' : t.status === 'in_progress' ? 'bg-amber-500' : 'bg-gray-600'}`}></span>
                    <span className="text-gray-300 flex-1 truncate">{t.title}</span>
                    <span className={`badge text-[10px] ${t.status === 'completed' ? 'badge-success' : t.status === 'in_progress' ? 'badge-warning' : 'badge-info'}`}>{t.status}</span>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      )}

      {tab === 'Tasks' && (
        <div className="space-y-3">
          {tasks.length === 0 ? (
            <div className="card p-12 text-center">
              <div className="text-4xl mb-3 opacity-20">🎯</div>
              <p className="text-gray-500">No tasks for this project yet</p>
            </div>
          ) : (
            <div className="grid gap-2">
              {['in_progress', 'review', 'pending', 'completed', 'failed'].map(status => {
                const filtered = tasks.filter(t => t.status === status)
                if (filtered.length === 0) return null
                return (
                  <div key={status}>
                    <p className="text-[10px] font-semibold uppercase tracking-widest text-gray-600 mb-2 mt-3">
                      {status.replace('_', ' ')} ({filtered.length})
                    </p>
                    {filtered.map(t => (
                      <div key={t.id} onClick={() => navigate(`/tasks/${t.id}`)}
                        className="card-glow p-4 flex items-center justify-between mb-2 cursor-pointer">
                        <div className="flex items-center gap-3">
                          <span className={`w-2.5 h-2.5 rounded-full ${
                            status === 'completed' ? 'bg-emerald-500' :
                            status === 'in_progress' ? 'bg-amber-500 animate-pulse' :
                            status === 'review' ? 'bg-violet-500' :
                            status === 'failed' ? 'bg-red-500' : 'bg-gray-600'
                          }`}></span>
                          <div>
                            <p className="text-sm text-white font-medium">{t.title}</p>
                            {t.description && <p className="text-xs text-gray-600 mt-0.5 truncate max-w-md">{t.description}</p>}
                          </div>
                        </div>
                        <div className="flex items-center gap-2">
                          {t.priority && <span className="badge badge-warning text-[10px]">{t.priority}</span>}
                          <span className={`badge text-[10px] ${
                            status === 'completed' ? 'badge-success' :
                            status === 'in_progress' ? 'badge-warning' :
                            status === 'review' ? 'badge-info' :
                            status === 'failed' ? 'badge-error' : 'badge-info'
                          }`}>{status}</span>
                        </div>
                      </div>
                    ))}
                  </div>
                )
              })}
            </div>
          )}
        </div>
      )}

      {tab === 'Repos' && (
        <div className="space-y-4">
          <div className="flex justify-end">
            <button onClick={() => setShowRepoForm(!showRepoForm)} className="btn-glow">+ Add Repository</button>
          </div>

          {showRepoForm && (
            <form onSubmit={handleAddRepo} className="card p-5 space-y-4">
              <h3 className="font-semibold text-white">Add Repository</h3>
              <div className="grid grid-cols-2 gap-4">
                <div>
                  <label className="block text-xs font-medium text-gray-500 mb-1.5">Connection Type *</label>
                  <select value={repoForm.connection_type} onChange={e => setRepoForm({...repoForm, connection_type: e.target.value})} className="input-dark">
                    <option value="local">Local (repo on your machine)</option>
                    <option value="ssh">SSH (git@github.com:...)</option>
                    <option value="https">HTTPS (https://github.com/...)</option>
                  </select>
                </div>
                <div>
                  <label className="block text-xs font-medium text-gray-500 mb-1.5">Name *</label>
                  <input value={repoForm.name} onChange={e => setRepoForm({...repoForm, name: e.target.value})} required placeholder="my-repo" className="input-dark" />
                </div>

                {repoForm.connection_type === 'local' ? (
                  <div className="col-span-2">
                    <label className="block text-xs font-medium text-gray-500 mb-1.5">Local Path *</label>
                    <input value={repoForm.local_path} onChange={e => setRepoForm({...repoForm, local_path: e.target.value, repo_url: e.target.value})} required placeholder="/home/user/projects/my-app" className="input-dark" />
                    <p className="text-[10px] text-gray-700 mt-1">Absolute path to the git repo on your machine. Use CLI: <code className="text-violet-400">agentforge attach /path</code></p>
                  </div>
                ) : (
                  <>
                    <div className="col-span-2">
                      <label className="block text-xs font-medium text-gray-500 mb-1.5">
                        {repoForm.connection_type === 'ssh' ? 'SSH URL *' : 'HTTPS URL *'}
                      </label>
                      <input value={repoForm.repo_url} onChange={e => setRepoForm({...repoForm, repo_url: e.target.value})} required
                        placeholder={repoForm.connection_type === 'ssh' ? 'git@github.com:user/repo.git' : 'https://github.com/user/repo.git'}
                        className="input-dark" />
                      <p className="text-[10px] text-gray-700 mt-1">
                        {repoForm.connection_type === 'ssh'
                          ? 'The server will clone via SSH. Requires SSH keys configured on the worker or server.'
                          : 'The server will clone via HTTPS. May require a token for private repos.'}
                      </p>
                    </div>
                  </>
                )}

                <div>
                  <label className="block text-xs font-medium text-gray-500 mb-1.5">Platform</label>
                  <select value={repoForm.git_platform} onChange={e => setRepoForm({...repoForm, git_platform: e.target.value})} className="input-dark">
                    <option value="github">GitHub</option>
                    <option value="gitlab">GitLab</option>
                    <option value="bitbucket">Bitbucket</option>
                  </select>
                </div>
                <div>
                  <label className="block text-xs font-medium text-gray-500 mb-1.5">Description</label>
                  <input value={repoForm.description} onChange={e => setRepoForm({...repoForm, description: e.target.value})} placeholder="Brief description..." className="input-dark" />
                </div>
              </div>
              <div className="flex gap-2">
                <button type="submit" className="btn-glow">Add</button>
                <button type="button" onClick={() => setShowRepoForm(false)} className="text-sm text-gray-500 hover:text-gray-300">Cancel</button>
              </div>
            </form>
          )}

          <div className="grid gap-3">
            {repos.map(r => (
              <div key={r.id} className="card-glow p-5 flex items-center justify-between">
                <div className="flex items-center gap-4">
                  <div className="w-10 h-10 rounded-xl bg-violet-500/10 flex items-center justify-center text-lg">
                    {r.connection_type === 'ssh' ? '🔑' : r.connection_type === 'local' ? '💻' : '🔗'}
                  </div>
                  <div>
                    <h4 className="font-medium text-white">{r.name}</h4>
                    <p className="text-xs text-gray-600 font-mono mt-0.5">
                      {r.connection_type === 'local' && r.local_path ? r.local_path : r.repo_url}
                    </p>
                    {r.connection_type === 'local' && r.repo_url && r.local_path && (
                      <p className="text-[10px] text-gray-700 font-mono mt-0.5">origin: {r.repo_url}</p>
                    )}
                  </div>
                </div>
                <div className="flex items-center gap-3">
                  <span className="badge badge-info text-[10px]">{r.git_platform}</span>
                  <span className="badge badge-info text-[10px]">{r.connection_type}</span>
                  <span className={`badge text-[10px] ${r.rag_indexed ? 'badge-success' : 'badge-warning'}`}>
                    {r.rag_indexed ? 'Indexed' : 'Not indexed'}
                  </span>
                  <button onClick={() => handleScanRepo(r.id)} disabled={scanningRepo === r.id}
                    className="text-xs text-violet-400 hover:text-violet-300 disabled:opacity-50 flex items-center gap-1">
                    {scanningRepo === r.id ? (
                      <><span className="w-2.5 h-2.5 border border-violet-400/30 border-t-violet-400 rounded-full animate-spin"></span> Scanning...</>
                    ) : 'Scan'}
                  </button>
                  <button onClick={() => handleDeleteRepo(r.id)} className="text-xs text-red-400 hover:text-red-300">Delete</button>
                </div>
              </div>
            ))}
            {repos.length === 0 && (
              <div className="card p-12 text-center">
                <div className="text-4xl mb-3 opacity-20">📁</div>
                <p className="text-gray-500">No repositories yet</p>
                <p className="text-xs text-gray-700 mt-1">Add a repo to start scanning and indexing code</p>
              </div>
            )}
          </div>

          {scanResult && (
            <div className={`card p-4 flex items-center justify-between ${scanResult.success ? 'border-emerald-500/20 bg-emerald-500/5' : 'border-red-500/20 bg-red-500/5'}`}>
              <p className={`text-xs ${scanResult.success ? 'text-emerald-400' : 'text-red-400'}`}>
                {scanResult.success ? '📡' : '❌'} {scanResult.message}
              </p>
              <button onClick={() => setScanResult(null)} className="text-xs text-gray-600 hover:text-gray-400">Dismiss</button>
            </div>
          )}
        </div>
      )}

      {tab === 'Docs' && (
        <div className="space-y-4">
          <div className="flex justify-end">
            <button onClick={() => setShowNoteForm(!showNoteForm)} className="btn-glow">+ New Note</button>
          </div>

          {showNoteForm && (
            <form onSubmit={handleAddNote} className="card p-5 space-y-4">
              <h3 className="font-semibold text-white">New Note</h3>
              <input value={noteForm.title} onChange={e => setNoteForm({...noteForm, title: e.target.value})} required placeholder="Note title" className="input-dark" />
              <textarea value={noteForm.content} onChange={e => setNoteForm({...noteForm, content: e.target.value})} placeholder="Write your note (markdown supported)..." rows={6}
                className="w-full px-4 py-3 bg-white/[0.03] border border-white/[0.06] rounded-xl text-sm text-gray-300 placeholder-gray-600 focus:outline-none focus:ring-1 focus:ring-violet-500/25 resize-none font-mono" />
              <div className="flex gap-2">
                <button type="submit" className="btn-glow">Save</button>
                <button type="button" onClick={() => setShowNoteForm(false)} className="text-sm text-gray-500 hover:text-gray-300">Cancel</button>
              </div>
            </form>
          )}

          <div className="grid grid-cols-2 gap-3">
            {notes.map(n => (
              <div key={n.id} className="card-glow p-5 group">
                <div className="flex items-start justify-between mb-2">
                  <h4 className="font-medium text-white">{n.title}</h4>
                  <button onClick={() => handleDeleteNote(n.id)}
                    className="text-xs text-red-400/0 group-hover:text-red-400/80 transition-colors">Delete</button>
                </div>
                <p className="text-xs text-gray-500 line-clamp-4 whitespace-pre-wrap">{n.content || 'Empty note'}</p>
                {n.pinned && <span className="badge badge-warning text-[10px] mt-3 inline-block">Pinned</span>}
              </div>
            ))}
            {notes.length === 0 && (
              <div className="col-span-2 card p-12 text-center">
                <div className="text-4xl mb-3 opacity-20">📝</div>
                <p className="text-gray-500">No documentation notes yet</p>
                <p className="text-xs text-gray-700 mt-1">Add notes to document decisions, architecture, and more</p>
              </div>
            )}
          </div>
        </div>
      )}

      {tab === 'Team' && (() => {
        const leader = projectAgents.find(a => a.role === 'leader')
        const subAgents = projectAgents.filter(a => a.role !== 'leader')
        const assignedTypes = new Set(projectAgents.map(a => a.agent_type))
        const unassigned = availableAgents.filter(a => !assignedTypes.has(a.type))

        const AGENT_ICONS = { leader: '👑', backend: '⚙️', frontend: '🎨', qa: '🧪', auditor: '🛡️' }

        return (
          <div className="space-y-6">
            <div className="flex items-center justify-between">
              <p className="text-sm text-gray-500">Configure which agents work on this project</p>
              <div className="flex gap-2">
                <button onClick={handleAutoGenerate} disabled={autoGenerating}
                  className="px-4 py-2.5 bg-gradient-to-r from-cyan-600/80 to-violet-600/80 text-white rounded-xl font-medium text-sm shadow-lg shadow-cyan-500/10 hover:shadow-cyan-500/20 transition-all disabled:opacity-50 flex items-center gap-2">
                  {autoGenerating ? (
                    <><span className="w-3 h-3 border border-white/30 border-t-white rounded-full animate-spin"></span> Analyzing...</>
                  ) : (
                    <><span>🧠</span> AI Auto-Generate</>
                  )}
                </button>
                <button onClick={() => setShowAgentForm(!showAgentForm)} className="btn-glow">+ Add Agent</button>
              </div>
            </div>

            {autoResult && (
              <div className={`card p-4 ${autoResult.error ? 'border-red-500/20 bg-red-500/5' : 'border-emerald-500/20 bg-emerald-500/5'}`}>
                {autoResult.error ? (
                  <p className="text-xs text-red-400">{autoResult.error}</p>
                ) : (
                  <div>
                    <p className="text-xs text-emerald-400 font-medium mb-2">AI created {autoResult.total} agents:</p>
                    <div className="space-y-1">
                      {autoResult.created?.map((a, i) => (
                        <div key={i} className="flex items-center gap-2 text-xs">
                          <span className={`w-1.5 h-1.5 rounded-full ${a.is_active ? 'bg-emerald-500' : 'bg-gray-600'}`}></span>
                          <span className="text-white font-medium capitalize">{a.agent_type}</span>
                          <span className="text-gray-600">—</span>
                          <span className="text-gray-500">{a.reason}</span>
                          {a.optional && <span className="badge badge-neutral text-[9px]">optional</span>}
                        </div>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            )}

            {showAgentForm && (
              <div className="card p-5 space-y-4">
                <div className="flex items-center justify-between">
                  <h3 className="font-semibold text-white">Add Agent to Project</h3>
                  <div className="flex gap-1 p-0.5 bg-white/[0.02] border border-white/[0.06] rounded-lg">
                    {[
                      { id: 'manual', label: 'Manual' },
                      { id: 'ai', label: '🧠 AI' },
                      { id: 'document', label: '📄 Doc' },
                    ].map(m => (
                      <button key={m.id} type="button" onClick={() => setAgentFormMode(m.id)}
                        className={`px-3 py-1 text-[11px] rounded-md font-medium transition-all ${agentFormMode === m.id ? 'bg-violet-500/10 text-violet-400' : 'text-gray-600'}`}>
                        {m.label}
                      </button>
                    ))}
                  </div>
                </div>

                {agentFormMode === 'manual' && (
                  <form onSubmit={handleAddAgent} className="space-y-4">
                    {unassigned.length === 0 ? (
                      <p className="text-xs text-gray-500">All available agents are already assigned.</p>
                    ) : (
                      <>
                        <div className="grid grid-cols-2 gap-4">
                          <div>
                            <label className="block text-xs font-medium text-gray-500 mb-1.5">Agent *</label>
                            <select value={agentForm.agent_type} onChange={e => setAgentForm({...agentForm, agent_type: e.target.value})} className="input-dark" required>
                              <option value="">Select agent...</option>
                              {unassigned.map(a => (
                                <option key={a.type} value={a.type}>{a.label} — {a.description}</option>
                              ))}
                            </select>
                          </div>
                          <div>
                            <label className="block text-xs font-medium text-gray-500 mb-1.5">Role</label>
                            <select value={agentForm.role} onChange={e => setAgentForm({...agentForm, role: e.target.value})} className="input-dark">
                              <option value="sub_agent">Sub-Agent</option>
                              {!leader && <option value="leader">Leader</option>}
                            </select>
                          </div>
                          <div>
                            <label className="block text-xs font-medium text-gray-500 mb-1.5">Model override <span className="text-gray-700">(optional)</span></label>
                            <input value={agentForm.model_id} onChange={e => setAgentForm({...agentForm, model_id: e.target.value})} placeholder="anthropic/claude-sonnet-4-20250514" className="input-dark" />
                          </div>
                          <div className="grid grid-cols-2 gap-3">
                            <div>
                              <label className="block text-xs font-medium text-gray-500 mb-1.5">Temperature</label>
                              <input type="number" step="0.1" min="0" max="2" value={agentForm.temperature} onChange={e => setAgentForm({...agentForm, temperature: e.target.value})} placeholder="0.3" className="input-dark" />
                            </div>
                            <div>
                              <label className="block text-xs font-medium text-gray-500 mb-1.5">Max Tokens</label>
                              <input type="number" value={agentForm.max_tokens} onChange={e => setAgentForm({...agentForm, max_tokens: e.target.value})} placeholder="4096" className="input-dark" />
                            </div>
                          </div>
                        </div>
                        <div className="flex gap-2">
                          <button type="submit" className="btn-glow">Add</button>
                          <button type="button" onClick={() => setShowAgentForm(false)} className="text-sm text-gray-500 hover:text-gray-300">Cancel</button>
                        </div>
                      </>
                    )}
                  </form>
                )}

                {agentFormMode === 'ai' && (
                  <div className="space-y-4">
                    <p className="text-xs text-gray-500">Describe what you need — the AI will create the agent and assign it to this project.</p>
                    <textarea value={aiAgentPrompt} onChange={e => setAiAgentPrompt(e.target.value)} rows={4}
                      placeholder={"Necesito un agente que revise seguridad OWASP...\nUn agente de documentación que genere READMEs...\nUn agente DevOps para CI/CD y Docker..."}
                      className="input-dark resize-none" />
                    <div className="flex gap-2">
                      <button onClick={handleAiCreateAgent} disabled={agentCreating || !aiAgentPrompt.trim()}
                        className="px-4 py-2.5 bg-gradient-to-r from-cyan-600 to-violet-600 text-white rounded-xl font-medium text-sm shadow-lg shadow-cyan-500/10 transition-all disabled:opacity-50 flex items-center gap-2">
                        {agentCreating ? (
                          <><span className="w-3 h-3 border-2 border-white/30 border-t-white rounded-full animate-spin"></span> Creating...</>
                        ) : (
                          <><span>🧠</span> Generate &amp; Add</>
                        )}
                      </button>
                      <button type="button" onClick={() => setShowAgentForm(false)} className="text-sm text-gray-500 hover:text-gray-300">Cancel</button>
                    </div>
                  </div>
                )}

                {agentFormMode === 'document' && (
                  <div className="space-y-4">
                    <p className="text-xs text-gray-500">Paste a .md, YAML, or any text defining an agent. AI will parse and create it.</p>
                    <textarea value={rawAgentDoc} onChange={e => setRawAgentDoc(e.target.value)} rows={10} spellCheck={false}
                      placeholder={"# Security Scanner\n\nReviews code for OWASP vulnerabilities.\n\n## Skills\n- SQL injection detection\n- XSS scanning\n- Secrets in code\n\n## Prompt\nYou are a security expert..."}
                      className="w-full px-4 py-3 bg-[#0d0d14] border border-white/[0.08] rounded-xl text-xs text-gray-300 placeholder-gray-600 focus:outline-none focus:ring-1 focus:ring-violet-500/25 resize-none font-mono leading-relaxed" />
                    <div className="flex gap-2">
                      <button onClick={handleDocCreateAgent} disabled={agentCreating || !rawAgentDoc.trim()}
                        className="btn-glow flex items-center gap-2 disabled:opacity-50">
                        {agentCreating ? (
                          <><span className="w-3 h-3 border-2 border-white/30 border-t-white rounded-full animate-spin"></span> Parsing...</>
                        ) : (
                          <><span>📄</span> Parse &amp; Add</>
                        )}
                      </button>
                      <button type="button" onClick={() => setShowAgentForm(false)} className="text-sm text-gray-500 hover:text-gray-300">Cancel</button>
                    </div>
                  </div>
                )}
              </div>
            )}

            {/* Leader */}
            <div>
              <p className="text-[10px] font-semibold uppercase tracking-widest text-gray-600 mb-3">Leader Agent</p>
              {leader ? (
                <div className="card-glow p-5 border-l-2 border-l-violet-500">
                  <div className="flex items-center justify-between">
                    <div className="flex items-center gap-4">
                      <div className="w-12 h-12 rounded-xl bg-gradient-to-br from-violet-600/20 to-cyan-600/20 flex items-center justify-center text-2xl">
                        👑
                      </div>
                      <div>
                        <h4 className="font-semibold text-white capitalize">{leader.agent_type}</h4>
                        <p className="text-xs text-gray-500 font-mono mt-0.5">{leader.model_id || leader.default_model_id || 'default model'}</p>
                      </div>
                    </div>
                    <div className="flex items-center gap-3">
                      <span className="badge badge-info text-[10px]">Leader</span>
                      <span className={`badge text-[10px] ${leader.is_active ? 'badge-success' : 'badge-error'}`}>
                        {leader.is_active ? 'Active' : 'Disabled'}
                      </span>
                      <button onClick={() => handleToggleGlobal(leader)} className={`text-xs ${leader.is_global ? 'text-cyan-400' : 'text-gray-600 hover:text-cyan-400'}`} title="Toggle global">
                        {leader.is_global ? '🌐 Global' : '🔒 Local'}
                      </button>
                      <button onClick={() => handleToggleAgent(leader)} className="text-xs text-violet-400 hover:text-violet-300">
                        {leader.is_active ? 'Disable' : 'Enable'}
                      </button>
                      <button onClick={() => handleRemoveAgent(leader.id)} className="text-xs text-red-400 hover:text-red-300">Remove</button>
                    </div>
                  </div>
                  {(leader.temperature != null || leader.max_tokens != null) && (
                    <div className="flex gap-4 mt-3 text-[10px] text-gray-600">
                      {leader.temperature != null && <span>temp: {leader.temperature}</span>}
                      {leader.max_tokens != null && <span>max_tokens: {leader.max_tokens}</span>}
                    </div>
                  )}
                </div>
              ) : (
                <div className="card p-8 text-center border-dashed">
                  <p className="text-xs text-gray-600">No leader assigned. Add an agent and set its role to Leader.</p>
                </div>
              )}
            </div>

            {/* Sub-agents */}
            <div>
              <p className="text-[10px] font-semibold uppercase tracking-widest text-gray-600 mb-3">Sub-Agents ({subAgents.length})</p>
              <div className="grid gap-3">
                {subAgents.map(agent => (
                  <div key={agent.id} className={`card-glow p-5 flex items-center justify-between ${!agent.is_active ? 'opacity-50' : ''}`}>
                    <div className="flex items-center gap-4">
                      <div className="w-10 h-10 rounded-xl bg-white/[0.04] flex items-center justify-center text-lg">
                        {AGENT_ICONS[agent.agent_type] || '🤖'}
                      </div>
                      <div>
                        <h4 className="font-medium text-white capitalize">{agent.agent_type}</h4>
                        <p className="text-xs text-gray-600 font-mono mt-0.5">{agent.model_id || agent.default_model_id || 'default model'}</p>
                      </div>
                    </div>
                    <div className="flex items-center gap-3">
                      {(agent.temperature != null || agent.max_tokens != null) && (
                        <span className="text-[10px] text-gray-700">
                          {agent.temperature != null ? `t:${agent.temperature}` : ''}{agent.max_tokens != null ? ` tk:${agent.max_tokens}` : ''}
                        </span>
                      )}
                      <span className="badge badge-neutral text-[10px]">Sub-Agent</span>
                      <span className={`badge text-[10px] ${agent.is_active ? 'badge-success' : 'badge-error'}`}>
                        {agent.is_active ? 'Active' : 'Disabled'}
                      </span>
                      {!leader && (
                        <button onClick={() => handlePromoteLeader(agent)} className="text-xs text-amber-400 hover:text-amber-300">Promote</button>
                      )}
                      <button onClick={() => handleToggleGlobal(agent)} className={`text-xs ${agent.is_global ? 'text-cyan-400' : 'text-gray-600 hover:text-cyan-400'}`} title="Toggle global">
                        {agent.is_global ? '🌐' : '🔒'}
                      </button>
                      <button onClick={() => handleToggleAgent(agent)} className="text-xs text-violet-400 hover:text-violet-300">
                        {agent.is_active ? 'Disable' : 'Enable'}
                      </button>
                      <button onClick={() => handleRemoveAgent(agent.id)} className="text-xs text-red-400 hover:text-red-300">Remove</button>
                    </div>
                  </div>
                ))}
                {subAgents.length === 0 && (
                  <div className="card p-8 text-center">
                    <p className="text-xs text-gray-600">No sub-agents assigned yet. Add agents to build your team.</p>
                  </div>
                )}
              </div>
            </div>
          </div>
        )
      })()}
    </div>
  )
}
