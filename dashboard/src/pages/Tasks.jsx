import { api } from '../lib/api'
import { useApi } from '../hooks/useApi'

const STATUS_COLORS = {
  pending: 'bg-gray-700 text-gray-300',
  planning: 'bg-blue-900 text-blue-300',
  in_progress: 'bg-yellow-900 text-yellow-300',
  review: 'bg-purple-900 text-purple-300',
  completed: 'bg-green-900 text-green-300',
  failed: 'bg-red-900 text-red-300',
  cancelled: 'bg-gray-800 text-gray-500',
}

const COLUMNS = ['pending', 'in_progress', 'review', 'completed']
const COLUMN_LABELS = {
  pending: 'Pendiente',
  in_progress: 'En progreso',
  review: 'En revisión',
  completed: 'Completada',
}

export default function Tasks() {
  const { data: tasks, loading, error } = useApi(api.getTasks)

  if (loading) return <p className="text-gray-400">Cargando tareas...</p>
  if (error) return <p className="text-red-400">Error: {error}</p>

  const grouped = {}
  COLUMNS.forEach((col) => (grouped[col] = []))
  tasks?.forEach((t) => {
    const col = COLUMNS.includes(t.status) ? t.status : 'pending'
    grouped[col].push(t)
  })

  return (
    <div>
      <h2 className="text-2xl font-bold mb-6">Tareas (Kanban)</h2>
      <div className="grid grid-cols-4 gap-4">
        {COLUMNS.map((col) => (
          <div key={col} className="bg-gray-900 rounded-lg p-3 min-h-[200px]">
            <h3 className="text-sm font-medium text-gray-400 mb-3 uppercase tracking-wider">
              {COLUMN_LABELS[col]} ({grouped[col].length})
            </h3>
            <div className="flex flex-col gap-2">
              {grouped[col].map((task) => (
                <div key={task.id} className="p-3 bg-gray-800 rounded-lg border border-gray-700">
                  <p className="text-sm font-medium mb-1">{task.title}</p>
                  <div className="flex gap-1 flex-wrap">
                    <span className={`text-xs px-1.5 py-0.5 rounded ${STATUS_COLORS[task.status]}`}>
                      {task.status}
                    </span>
                    {task.total_tokens > 0 && (
                      <span className="text-xs px-1.5 py-0.5 rounded bg-gray-700 text-gray-400">
                        {task.total_tokens.toLocaleString()} tokens
                      </span>
                    )}
                  </div>
                  {task.pr_url && (
                    <a href={task.pr_url} target="_blank" rel="noopener noreferrer"
                       className="text-xs text-brand-500 hover:underline mt-1 block">
                      Ver PR
                    </a>
                  )}
                </div>
              ))}
            </div>
          </div>
        ))}
      </div>
    </div>
  )
}
