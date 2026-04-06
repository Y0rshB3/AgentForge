import { api } from '../lib/api'
import { useApi } from '../hooks/useApi'

function StatCard({ icon, label, value, gradient }) {
  return (
    <div className={`rounded-2xl p-5 ${gradient} border border-white/[0.04]`}>
      <div className="w-10 h-10 rounded-xl bg-white/10 backdrop-blur flex items-center justify-center text-xl mb-3">{icon}</div>
      <p className="text-sm text-gray-400">{label}</p>
      <p className="text-2xl font-bold text-white mt-1">{value}</p>
    </div>
  )
}

export default function Dashboard() {
  const { data: metrics } = useApi(api.getOverviewMetrics)
  const { data: agents } = useApi(api.getAgents)
  const { data: tasks } = useApi(api.getTasks)

  const m = metrics || { total_tasks: 0, completed: 0, failed: 0, total_tokens: 0, estimated_cost_usd: 0 }
  const rate = m.total_tasks > 0 ? ((m.completed / m.total_tasks) * 100).toFixed(1) : '100'

  return (
    <div className="space-y-6">
      {/* Hero */}
      <div className="rounded-2xl p-8 relative overflow-hidden bg-gradient-to-r from-violet-600/20 via-violet-500/10 to-cyan-500/10 border border-violet-500/10">
        <div className="absolute top-0 right-0 w-80 h-80 bg-violet-500/10 rounded-full -translate-y-1/2 translate-x-1/4 blur-[80px]"></div>
        <div className="absolute bottom-0 left-0 w-60 h-60 bg-cyan-500/8 rounded-full translate-y-1/2 -translate-x-1/4 blur-[60px]"></div>
        <div className="relative">
          <h1 className="text-2xl font-bold text-white">Welcome to AgentForge</h1>
          <p className="text-gray-400 mt-1">Your autonomous multi-agent development system</p>
          <div className="flex gap-3 mt-5">
            <a href="/projects" className="inline-flex items-center gap-2 px-5 py-2.5 bg-violet-500/15 border border-violet-500/20 rounded-xl text-sm font-medium text-violet-300 hover:bg-violet-500/25 transition-all backdrop-blur">
              📁 Projects <span className="text-violet-500">→</span>
            </a>
            <a href="/tasks" className="inline-flex items-center gap-2 px-5 py-2.5 bg-white/5 border border-white/[0.08] rounded-xl text-sm font-medium text-gray-300 hover:bg-white/[0.08] transition-all backdrop-blur">
              ⚡ New Task <span className="text-gray-500">→</span>
            </a>
          </div>
        </div>
      </div>

      {/* Stats */}
      <div className="grid grid-cols-4 gap-4">
        <StatCard icon="🤖" label="Active Agents" value={agents?.length || 5} gradient="bg-violet-500/[0.06]" />
        <StatCard icon="✅" label="Success Rate" value={`${rate}%`} gradient="bg-emerald-500/[0.06]" />
        <StatCard icon="🔤" label="Total Tokens" value={m.total_tokens.toLocaleString()} gradient="bg-cyan-500/[0.06]" />
        <StatCard icon="💰" label="Est. Cost" value={`$${m.estimated_cost_usd.toFixed(2)}`} gradient="bg-amber-500/[0.06]" />
      </div>

      <div className="grid grid-cols-3 gap-6">
        {/* Recent Tasks */}
        <div className="col-span-2 card p-6">
          <div className="flex items-center justify-between mb-4">
            <h3 className="font-semibold text-white">Recent Tasks</h3>
            <a href="/tasks" className="text-xs text-violet-400 hover:text-violet-300 font-medium">View all →</a>
          </div>
          <div className="space-y-2">
            {(tasks || []).slice(0, 5).map((t) => (
              <div key={t.id} className="flex items-center justify-between p-3 rounded-xl bg-white/[0.02] hover:bg-violet-500/[0.04] border border-transparent hover:border-violet-500/10 transition-all">
                <div className="flex items-center gap-3 min-w-0">
                  <div className={`w-2 h-2 rounded-full flex-shrink-0 ${
                    t.status === 'completed' ? 'bg-emerald-400' : t.status === 'failed' ? 'bg-red-400' : t.status === 'in_progress' ? 'bg-amber-400' : 'bg-gray-600'
                  }`}></div>
                  <div className="min-w-0">
                    <p className="text-sm font-medium text-gray-300 truncate">{t.title}</p>
                    <p className="text-xs text-gray-600">{t.priority} priority</p>
                  </div>
                </div>
                <span className={`badge ${
                  t.status === 'completed' ? 'badge-success' : t.status === 'failed' ? 'badge-error' : t.status === 'in_progress' ? 'badge-warning' : 'badge-neutral'
                }`}>{t.status}</span>
              </div>
            ))}
            {(!tasks || tasks.length === 0) && (
              <p className="text-center text-sm text-gray-600 py-8">No tasks yet. Create one to get started.</p>
            )}
          </div>
        </div>

        {/* Agents Status */}
        <div className="card p-6">
          <div className="flex items-center justify-between mb-4">
            <h3 className="font-semibold text-white">Agents</h3>
            <a href="/agents" className="text-xs text-violet-400 hover:text-violet-300 font-medium">Configure →</a>
          </div>
          {(agents || []).map((a) => (
            <div key={a.agent_type} className="flex items-center justify-between py-3 border-b border-white/[0.04] last:border-0">
              <div className="flex items-center gap-3">
                <div className="w-8 h-8 rounded-lg bg-violet-500/10 flex items-center justify-center text-sm">🤖</div>
                <div>
                  <p className="text-sm font-medium text-gray-300 capitalize">{a.agent_type}</p>
                  <p className="text-[11px] text-gray-600 font-mono">{a.model_id.split('/').pop()}</p>
                </div>
              </div>
              <div className="w-2 h-2 rounded-full bg-emerald-400 shadow-sm shadow-emerald-400/50"></div>
            </div>
          ))}
        </div>
      </div>
    </div>
  )
}
