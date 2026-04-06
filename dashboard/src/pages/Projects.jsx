import { useState } from 'react'
import { api } from '../lib/api'
import { useApi } from '../hooks/useApi'

export default function Projects() {
  const { data: projects, loading, error, refetch } = useApi(api.getProjects)
  const [showForm, setShowForm] = useState(false)

  const handleCreate = async (e) => {
    e.preventDefault()
    const fd = new FormData(e.target)
    await api.createProject({
      name: fd.get('name'),
      repo_url: fd.get('repo_url'),
      git_platform: fd.get('platform'),
    })
    setShowForm(false)
    refetch()
  }

  const handleScan = async (id) => {
    await api.scanProject(id, true)
    refetch()
  }

  if (loading) return <p className="text-gray-400">Cargando proyectos...</p>
  if (error) return <p className="text-red-400">Error: {error}</p>

  return (
    <div>
      <div className="flex items-center justify-between mb-6">
        <h2 className="text-2xl font-bold">Proyectos</h2>
        <button
          onClick={() => setShowForm(!showForm)}
          className="px-4 py-2 bg-brand-600 hover:bg-brand-700 rounded-lg text-sm font-medium transition-colors"
        >
          + Nuevo Proyecto
        </button>
      </div>

      {showForm && (
        <form onSubmit={handleCreate} className="mb-6 p-4 bg-gray-900 rounded-lg flex gap-3 items-end">
          <div className="flex-1">
            <label className="block text-xs text-gray-400 mb-1">Nombre</label>
            <input name="name" required className="w-full px-3 py-2 bg-gray-800 rounded border border-gray-700 text-sm" />
          </div>
          <div className="flex-1">
            <label className="block text-xs text-gray-400 mb-1">URL del Repositorio</label>
            <input name="repo_url" required className="w-full px-3 py-2 bg-gray-800 rounded border border-gray-700 text-sm" />
          </div>
          <div>
            <label className="block text-xs text-gray-400 mb-1">Plataforma</label>
            <select name="platform" className="px-3 py-2 bg-gray-800 rounded border border-gray-700 text-sm">
              <option value="github">GitHub</option>
              <option value="gitlab">GitLab</option>
              <option value="bitbucket">Bitbucket</option>
            </select>
          </div>
          <button type="submit" className="px-4 py-2 bg-brand-600 hover:bg-brand-700 rounded text-sm">
            Crear
          </button>
        </form>
      )}

      <div className="grid gap-4">
        {projects?.map((p) => (
          <div key={p.id} className="p-4 bg-gray-900 rounded-lg border border-gray-800 flex items-center justify-between">
            <div>
              <h3 className="font-medium">{p.name}</h3>
              <p className="text-sm text-gray-400">{p.repo_url}</p>
              <div className="flex gap-2 mt-1">
                <span className="text-xs px-2 py-0.5 rounded bg-gray-800 text-gray-300">{p.git_platform}</span>
                <span className={`text-xs px-2 py-0.5 rounded ${p.rag_indexed ? 'bg-green-900 text-green-300' : 'bg-yellow-900 text-yellow-300'}`}>
                  {p.rag_indexed ? 'RAG indexado' : 'Sin indexar'}
                </span>
              </div>
            </div>
            <button
              onClick={() => handleScan(p.id)}
              className="px-3 py-1.5 bg-gray-800 hover:bg-gray-700 rounded text-sm transition-colors"
            >
              Re-scan
            </button>
          </div>
        ))}
        {projects?.length === 0 && (
          <p className="text-gray-500 text-center py-8">No hay proyectos. Crea uno para comenzar.</p>
        )}
      </div>
    </div>
  )
}
