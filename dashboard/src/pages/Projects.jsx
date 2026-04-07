import { useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../lib/api'
import { useApi } from '../hooks/useApi'

export default function Projects() {
  const { data: projects, loading, refetch } = useApi(api.getProjects)
  const [showForm, setShowForm] = useState(false)
  const [editingId, setEditingId] = useState(null)
  const [editName, setEditName] = useState('')
  const [editDesc, setEditDesc] = useState('')
  const [menuOpen, setMenuOpen] = useState(null)

  const handleCreate = async (e) => {
    e.preventDefault()
    const fd = new FormData(e.target)
    await api.createProject({ name: fd.get('name'), description: fd.get('description') || '' })
    setShowForm(false); refetch()
  }

  const handleDelete = async (id) => {
    if (!confirm('Delete this project and all its data?')) return
    await api.deleteProject(id)
    setMenuOpen(null); refetch()
  }

  const startEdit = (p) => {
    setEditingId(p.id); setEditName(p.name); setEditDesc(p.description || ''); setMenuOpen(null)
  }

  const saveEdit = async (id) => {
    await api.updateProject(id, { name: editName, description: editDesc })
    setEditingId(null); refetch()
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

      {/* Create form */}
      {showForm && (
        <form onSubmit={handleCreate} className="card p-5 space-y-4">
          <h3 className="font-semibold text-white">New Project</h3>
          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-medium text-gray-500 mb-1.5">Project Name *</label>
              <input name="name" required placeholder="my-saas-app" className="input-dark" />
            </div>
            <div>
              <label className="block text-xs font-medium text-gray-500 mb-1.5">Description</label>
              <input name="description" placeholder="Brief description..." className="input-dark" />
            </div>
          </div>
          <div className="flex gap-2">
            <button type="submit" className="btn-glow">Create</button>
            <button type="button" onClick={() => setShowForm(false)} className="text-sm text-gray-500 hover:text-gray-300">Cancel</button>
          </div>
        </form>
      )}

      {/* Projects grid — Dreams AI style cards */}
      <div className="grid grid-cols-3 gap-4">
        {(projects || []).map(p => {
          const repos = p.repositories || []
          const taskCount = 0 // would come from API in production
          const isMenuOpen = menuOpen === p.id

          return (
            <div key={p.id} className="card-glow p-5 relative group">
              {/* Menu button */}
              <div className="absolute top-4 right-4">
                <button onClick={(e) => { e.stopPropagation(); setMenuOpen(isMenuOpen ? null : p.id) }}
                  className="w-7 h-7 flex items-center justify-center rounded-lg text-gray-600 hover:text-gray-300 hover:bg-white/[0.06] transition-colors">
                  ⋮
                </button>

                {/* Dropdown menu */}
                {isMenuOpen && (
                  <>
                    <div className="fixed inset-0 z-10" onClick={() => setMenuOpen(null)}></div>
                    <div className="absolute right-0 top-8 z-20 w-36 py-1 bg-[#16161f] border border-white/[0.08] rounded-xl shadow-xl shadow-black/40">
                      <button onClick={() => startEdit(p)}
                        className="w-full text-left px-4 py-2 text-sm text-gray-400 hover:text-white hover:bg-white/[0.04] flex items-center gap-2">
                        <span className="text-xs">✏️</span> Edit
                      </button>
                      <button onClick={() => handleDelete(p.id)}
                        className="w-full text-left px-4 py-2 text-sm text-red-400/80 hover:text-red-400 hover:bg-red-500/5 flex items-center gap-2">
                        <span className="text-xs">🗑️</span> Delete
                      </button>
                    </div>
                  </>
                )}
              </div>

              {/* Content */}
              {editingId === p.id ? (
                <div className="space-y-3 pr-8">
                  <input value={editName} onChange={e => setEditName(e.target.value)} className="input-dark text-sm" />
                  <input value={editDesc} onChange={e => setEditDesc(e.target.value)} placeholder="Description..." className="input-dark text-sm" />
                  <div className="flex gap-2">
                    <button onClick={() => saveEdit(p.id)} className="text-xs text-violet-400 font-medium">Save</button>
                    <button onClick={() => setEditingId(null)} className="text-xs text-gray-500">Cancel</button>
                  </div>
                </div>
              ) : (
                <>
                  <h3 className="font-semibold text-white pr-8">{p.name}</h3>
                  {p.description && <p className="text-xs text-violet-400 mt-0.5">{p.description}</p>}

                  <div className="h-px bg-white/[0.04] my-4"></div>

                  {/* Status */}
                  <div className="space-y-2.5">
                    <div className="flex items-center justify-between">
                      <span className="text-xs text-gray-500">Status</span>
                      <span className="badge badge-info">Active</span>
                    </div>
                    <div className="flex items-center justify-between">
                      <span className="text-xs text-gray-500">Repos</span>
                      <span className="text-xs text-gray-300 font-medium">{repos.length}</span>
                    </div>
                  </div>

                  {/* Repos labels */}
                  {repos.length > 0 && (
                    <div className="flex flex-wrap gap-1.5 mt-4">
                      {repos.map(r => (
                        <span key={r.id} className={`badge text-[10px] ${
                          r.rag_indexed ? 'badge-success' : 'badge-warning'
                        }`}>{r.name}</span>
                      ))}
                    </div>
                  )}

                  {/* Footer */}
                  <div className="h-px bg-white/[0.04] my-4"></div>
                  <div className="flex items-center justify-between">
                    <div className="flex items-center gap-3 text-xs text-gray-600">
                      <span>📁 {repos.length}</span>
                      <span>🔗 {repos.filter(r => r.connection_type === 'https').length}</span>
                      <span>🔑 {repos.filter(r => r.connection_type === 'ssh').length}</span>
                    </div>
                    <Link to={`/projects/${p.id}`} className="text-xs text-violet-400 hover:text-violet-300 font-medium">
                      Open →
                    </Link>
                  </div>
                </>
              )}
            </div>
          )
        })}

        {/* Empty state */}
        {(projects || []).length === 0 && (
          <div className="col-span-3 card p-16 text-center">
            <div className="text-5xl mb-4 opacity-20">📁</div>
            <p className="text-gray-500 font-medium">No projects yet</p>
            <p className="text-xs text-gray-700 mt-1">Click "+ New Project" to create your first project</p>
          </div>
        )}
      </div>
    </div>
  )
}
