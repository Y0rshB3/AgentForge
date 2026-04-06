import { useState } from 'react'
import { api } from '../lib/api'
import { useApi } from '../hooks/useApi'

export default function Projects() {
  const { data: projects, loading, refetch } = useApi(api.getProjects)
  const [showForm, setShowForm] = useState(false)

  const handleCreate = async (e) => {
    e.preventDefault()
    const fd = new FormData(e.target)
    await api.createProject({ name: fd.get('name'), repo_url: fd.get('repo_url'), git_platform: fd.get('platform') })
    setShowForm(false)
    refetch()
  }

  if (loading) return <div className="flex items-center justify-center h-64"><div className="w-6 h-6 border-2 border-violet-500/30 border-t-violet-500 rounded-full animate-spin"></div></div>

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-xl font-bold text-white">Projects</h2>
          <p className="text-sm text-gray-600 mt-0.5">{projects?.length || 0} registered</p>
        </div>
        <button onClick={() => setShowForm(!showForm)} className="btn-glow">+ New Project</button>
      </div>

      {showForm && (
        <form onSubmit={handleCreate} className="card p-5 space-y-4">
          <h3 className="font-semibold text-white">Register New Project</h3>
          <div className="grid grid-cols-3 gap-4">
            <div>
              <label className="block text-xs font-medium text-gray-500 mb-1.5">Name</label>
              <input name="name" required placeholder="my-app" className="input-dark" />
            </div>
            <div>
              <label className="block text-xs font-medium text-gray-500 mb-1.5">Repository URL</label>
              <input name="repo_url" required placeholder="https://github.com/org/repo.git" className="input-dark" />
            </div>
            <div>
              <label className="block text-xs font-medium text-gray-500 mb-1.5">Platform</label>
              <select name="platform" className="input-dark">
                <option value="github">GitHub</option>
                <option value="gitlab">GitLab</option>
                <option value="bitbucket">Bitbucket</option>
              </select>
            </div>
          </div>
          <div className="flex gap-2">
            <button type="submit" className="btn-glow">Create</button>
            <button type="button" onClick={() => setShowForm(false)} className="px-4 py-2 text-sm text-gray-500 hover:text-gray-300 transition-colors">Cancel</button>
          </div>
        </form>
      )}

      <div className="grid gap-3">
        {projects?.map((p) => (
          <div key={p.id} className="card-glow p-5 flex items-center justify-between">
            <div className="flex items-center gap-4">
              <div className="w-11 h-11 rounded-xl bg-violet-500/10 border border-violet-500/10 flex items-center justify-center text-lg">📁</div>
              <div>
                <h3 className="font-semibold text-white">{p.name}</h3>
                <p className="text-xs text-gray-600 mt-0.5">{p.repo_url}</p>
                <div className="flex gap-2 mt-2">
                  <span className="badge badge-info">{p.git_platform}</span>
                  <span className={`badge ${p.rag_indexed ? 'badge-success' : 'badge-warning'}`}>
                    {p.rag_indexed ? 'RAG Indexed' : 'Not indexed'}
                  </span>
                </div>
              </div>
            </div>
            <button onClick={() => { api.scanProject(p.id, true); refetch() }}
              className="px-4 py-2 text-sm text-gray-500 hover:text-violet-400 bg-white/[0.03] hover:bg-violet-500/10 border border-white/[0.06] hover:border-violet-500/20 rounded-xl transition-all">
              Re-scan
            </button>
          </div>
        ))}
        {projects?.length === 0 && (
          <div className="card p-16 text-center">
            <div className="text-5xl mb-4 opacity-30">📁</div>
            <p className="text-gray-500">No projects yet</p>
            <p className="text-xs text-gray-700 mt-1">Click "New Project" to register your first repository</p>
          </div>
        )}
      </div>
    </div>
  )
}
