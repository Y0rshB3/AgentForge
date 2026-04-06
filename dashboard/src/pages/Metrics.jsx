import { api } from '../lib/api'
import { useApi } from '../hooks/useApi'

function StatCard({ label, value, sub }) {
  return (
    <div className="p-4 bg-gray-900 rounded-lg border border-gray-800">
      <p className="text-sm text-gray-400">{label}</p>
      <p className="text-2xl font-bold mt-1">{value}</p>
      {sub && <p className="text-xs text-gray-500 mt-1">{sub}</p>}
    </div>
  )
}

export default function Metrics() {
  const { data: metrics, loading, error } = useApi(api.getOverviewMetrics)

  if (loading) return <p className="text-gray-400">Cargando métricas...</p>
  if (error) return <p className="text-red-400">Error: {error}</p>
  if (!metrics) return null

  return (
    <div>
      <h2 className="text-2xl font-bold mb-6">Métricas</h2>

      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4 mb-8">
        <StatCard label="Total tareas" value={metrics.total_tasks} />
        <StatCard label="Completadas" value={metrics.completed} sub={`${metrics.failed} fallidas`} />
        <StatCard
          label="Tokens consumidos"
          value={metrics.total_tokens.toLocaleString()}
        />
        <StatCard
          label="Costo estimado"
          value={`$${metrics.estimated_cost_usd.toFixed(2)}`}
          sub="USD aproximado"
        />
      </div>

      <div className="p-4 bg-gray-900 rounded-lg border border-gray-800">
        <h3 className="font-medium mb-3">Resumen</h3>
        <div className="grid grid-cols-3 gap-4 text-sm">
          <div>
            <span className="text-gray-400">En progreso: </span>
            <span className="text-yellow-400">{metrics.in_progress}</span>
          </div>
          <div>
            <span className="text-gray-400">Completadas: </span>
            <span className="text-green-400">{metrics.completed}</span>
          </div>
          <div>
            <span className="text-gray-400">Fallidas: </span>
            <span className="text-red-400">{metrics.failed}</span>
          </div>
        </div>
      </div>
    </div>
  )
}
