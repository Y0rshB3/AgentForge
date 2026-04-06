import { useState } from 'react'
import { api } from '../lib/api'
import { useApi } from '../hooks/useApi'

export default function Teams() {
  const { data: teams, loading, refetch } = useApi(api.getTeams)
  const [name, setName] = useState('')

  const handleCreate = async () => {
    if (!name.trim()) return
    await api.createTeam({ name })
    setName(''); refetch()
  }

  if (loading) return <div className="flex items-center justify-center h-64"><div className="w-6 h-6 border-2 border-violet-500/30 border-t-violet-500 rounded-full animate-spin"></div></div>

  return (
    <div className="space-y-6">
      <h2 className="text-xl font-bold text-white">Teams</h2>

      <div className="flex gap-3">
        <input value={name} onChange={e => setName(e.target.value)} onKeyDown={e => e.key === 'Enter' && handleCreate()}
          placeholder="New team name..." className="input-dark flex-1 max-w-sm" />
        <button onClick={handleCreate} className="btn-glow">Create Team</button>
      </div>

      <div className="grid gap-4">
        {(teams || []).map(t => (
          <div key={t.id} className="card-glow p-5">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-3">
                <div className="w-10 h-10 rounded-xl bg-violet-500/10 flex items-center justify-center text-lg">👥</div>
                <div>
                  <h3 className="font-semibold text-white">{t.name}</h3>
                  <p className="text-xs text-gray-600">{(t.members || []).length} members</p>
                </div>
              </div>
            </div>
            {(t.members || []).length > 0 && (
              <div className="mt-3 flex gap-2">
                {t.members.map((m, i) => (
                  <span key={i} className="badge badge-neutral">{m.role || 'member'}</span>
                ))}
              </div>
            )}
          </div>
        ))}
        {(teams || []).length === 0 && (
          <div className="card p-12 text-center">
            <div className="text-4xl mb-3 opacity-30">👥</div>
            <p className="text-gray-500">No teams yet</p>
          </div>
        )}
      </div>
    </div>
  )
}
