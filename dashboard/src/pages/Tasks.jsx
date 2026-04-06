import { api } from '../lib/api'
import { useApi } from '../hooks/useApi'

const COLS = [
  { key: 'pending', label: 'Pending', dot: 'bg-gray-500' },
  { key: 'in_progress', label: 'In Progress', dot: 'bg-amber-400' },
  { key: 'review', label: 'Review', dot: 'bg-violet-400' },
  { key: 'completed', label: 'Completed', dot: 'bg-emerald-400' },
]

export default function Tasks() {
  const { data: tasks, loading } = useApi(api.getTasks)

  if (loading) return <div className="flex items-center justify-center h-64"><div className="w-6 h-6 border-2 border-violet-500/30 border-t-violet-500 rounded-full animate-spin"></div></div>

  const grouped = {}
  COLS.forEach(c => (grouped[c.key] = []))
  tasks?.forEach(t => { const k = grouped[t.status] ? t.status : 'pending'; grouped[k].push(t) })

  return (
    <div className="space-y-6">
      <h2 className="text-xl font-bold text-white">Tasks</h2>
      <div className="grid grid-cols-4 gap-4">
        {COLS.map(col => (
          <div key={col.key}>
            <div className="flex items-center gap-2 mb-3">
              <div className={`w-2 h-2 rounded-full ${col.dot}`}></div>
              <span className="text-sm font-semibold text-gray-400">{col.label}</span>
              <span className="text-xs text-gray-700 bg-white/5 rounded-full px-2 py-0.5">{grouped[col.key].length}</span>
            </div>
            <div className="space-y-2 min-h-[200px]">
              {grouped[col.key].map(t => (
                <div key={t.id} className="card-glow p-4">
                  <p className="text-sm font-medium text-gray-300 leading-snug">{t.title}</p>
                  <div className="flex items-center gap-2 mt-3">
                    <span className="badge badge-neutral">{t.priority}</span>
                    {t.total_tokens > 0 && <span className="text-[11px] text-gray-600">{t.total_tokens.toLocaleString()} tok</span>}
                  </div>
                  {t.pr_url && <a href={t.pr_url} target="_blank" rel="noopener noreferrer" className="text-xs text-violet-400 hover:text-violet-300 mt-2 block font-medium">View PR →</a>}
                </div>
              ))}
            </div>
          </div>
        ))}
      </div>
    </div>
  )
}
