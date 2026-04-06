import { api } from '../lib/api'
import { useApi } from '../hooks/useApi'

function Stat({ label, value, sub, icon }) {
  return (
    <div className="card p-5">
      <div className="flex items-center justify-between">
        <p className="text-sm text-gray-500">{label}</p>
        <div className="w-9 h-9 rounded-xl bg-violet-500/10 flex items-center justify-center text-base">{icon}</div>
      </div>
      <p className="text-3xl font-bold text-white mt-2">{value}</p>
      {sub && <p className="text-xs text-gray-600 mt-1">{sub}</p>}
    </div>
  )
}

export default function Analytics() {
  const { data: metrics, loading } = useApi(api.getOverviewMetrics)
  const { data: checks } = useApi(() => fetch('/api/v1/health/checks').then(r => r.json()))

  if (loading) return <div className="flex items-center justify-center h-64"><div className="w-6 h-6 border-2 border-violet-500/30 border-t-violet-500 rounded-full animate-spin"></div></div>

  const m = metrics || { total_tasks: 0, completed: 0, failed: 0, in_progress: 0, total_tokens: 0, estimated_cost_usd: 0 }
  const c = checks || { passed: 0, failed: 0, total: 0, checks: [] }

  return (
    <div className="space-y-6">
      <h2 className="text-xl font-bold text-white">Analytics & Health</h2>
      <div className="grid grid-cols-4 gap-4">
        <Stat icon="📋" label="Total Tasks" value={m.total_tasks} sub={`${m.in_progress} in progress`} />
        <Stat icon="✅" label="Completed" value={m.completed} sub={`${m.failed} failed`} />
        <Stat icon="🔤" label="Tokens Used" value={m.total_tokens.toLocaleString()} />
        <Stat icon="💰" label="Est. Cost" value={`$${m.estimated_cost_usd.toFixed(2)}`} sub="USD" />
      </div>

      <div className="card p-6">
        <div className="flex items-center justify-between mb-4">
          <h3 className="font-semibold text-white">System Health</h3>
          <span className={`badge ${c.failed === 0 ? 'badge-success' : 'badge-error'}`}>
            {c.failed === 0 ? 'Healthy' : `${c.failed} issues`}
          </span>
        </div>
        <div className="grid grid-cols-2 gap-2">
          {(c.checks || []).map((ch, i) => (
            <div key={i} className={`flex items-center gap-3 p-3 rounded-xl border ${
              ch.passed ? 'bg-white/[0.01] border-white/[0.04]' : ch.severity === 'warning' ? 'bg-amber-500/5 border-amber-500/10' : 'bg-red-500/5 border-red-500/10'
            }`}>
              <div className={`w-6 h-6 rounded-full flex items-center justify-center text-[11px] font-bold ${
                ch.passed ? 'bg-emerald-500/15 text-emerald-400' : ch.severity === 'warning' ? 'bg-amber-500/15 text-amber-400' : 'bg-red-500/15 text-red-400'
              }`}>{ch.passed ? '✓' : '!'}</div>
              <div className="min-w-0 flex-1">
                <p className="text-xs font-medium text-gray-400">{ch.check}</p>
                <p className="text-[11px] text-gray-600 truncate">{ch.message}</p>
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  )
}
