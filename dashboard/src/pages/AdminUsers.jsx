import { api } from '../lib/api'
import { useApi } from '../hooks/useApi'

export default function AdminUsers() {
  const { data: users, loading, refetch } = useApi(api.getUsers)

  if (loading) return <div className="flex items-center justify-center h-64"><div className="w-6 h-6 border-2 border-violet-500/30 border-t-violet-500 rounded-full animate-spin"></div></div>

  return (
    <div className="space-y-6">
      <h2 className="text-xl font-bold text-white">User Management</h2>

      <div className="card overflow-hidden">
        <table className="w-full text-sm">
          <thead><tr className="border-b border-white/[0.04]">
            <th className="text-left p-4 text-xs text-gray-500 uppercase">User</th>
            <th className="text-left p-4 text-xs text-gray-500 uppercase">Role</th>
            <th className="text-left p-4 text-xs text-gray-500 uppercase">Status</th>
            <th className="p-4"></th>
          </tr></thead>
          <tbody>
            {(users || []).map(u => (
              <tr key={u.id} className="border-b border-white/[0.02] hover:bg-white/[0.02]">
                <td className="p-4">
                  <span className="font-medium text-gray-200">{u.name}</span><br/>
                  <span className="text-xs text-gray-600">{u.email}</span>
                </td>
                <td className="p-4"><span className="badge badge-info">{u.role}</span></td>
                <td className="p-4"><span className={`badge ${u.is_active ? 'badge-success' : 'badge-error'}`}>{u.is_active ? 'Active' : 'Banned'}</span></td>
                <td className="p-4 text-right">
                  <button onClick={async () => { await api.toggleBan(u.id); refetch() }}
                    className={`text-xs ${u.is_active ? 'text-red-400' : 'text-emerald-400'}`}>
                    {u.is_active ? 'Ban' : 'Unban'}
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  )
}
