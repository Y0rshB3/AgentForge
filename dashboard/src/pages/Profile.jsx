import { useState, useEffect } from 'react'
import { api } from '../lib/api'

export default function Profile() {
  const [profile, setProfile] = useState(null)
  const [loading, setLoading] = useState(true)
  const [editing, setEditing] = useState(false)
  const [form, setForm] = useState({ name: '', email: '' })
  const [pwForm, setPwForm] = useState({ current_password: '', new_password: '' })
  const [message, setMessage] = useState(null)
  const [showPwForm, setShowPwForm] = useState(false)

  useEffect(() => {
    loadProfile()
  }, [])

  const loadProfile = async () => {
    try {
      const p = await api.getProfile()
      setProfile(p)
      setForm({ name: p.name, email: p.email })
    } catch (e) {
      setMessage({ type: 'error', text: e.message })
    } finally {
      setLoading(false)
    }
  }

  const handleSave = async () => {
    try {
      const updated = await api.updateProfile(form)
      setProfile(updated)
      setEditing(false)
      setMessage({ type: 'success', text: 'Profile updated' })
    } catch (e) {
      setMessage({ type: 'error', text: e.message })
    }
  }

  const handlePasswordChange = async (e) => {
    e.preventDefault()
    try {
      await api.changePassword(pwForm)
      setShowPwForm(false)
      setPwForm({ current_password: '', new_password: '' })
      setMessage({ type: 'success', text: 'Password changed' })
    } catch (e) {
      setMessage({ type: 'error', text: e.message })
    }
  }

  if (loading) return (
    <div className="flex items-center justify-center h-64">
      <div className="w-6 h-6 border-2 border-violet-500/30 border-t-violet-500 rounded-full animate-spin"></div>
    </div>
  )

  return (
    <div className="space-y-6 max-w-2xl">
      <h2 className="text-xl font-bold text-white">Profile</h2>

      {message && (
        <div className={`card p-3 ${message.type === 'success' ? 'border-emerald-500/20 bg-emerald-500/5' : 'border-red-500/20 bg-red-500/5'}`}>
          <div className="flex items-center justify-between">
            <p className={`text-xs ${message.type === 'success' ? 'text-emerald-400' : 'text-red-400'}`}>{message.text}</p>
            <button onClick={() => setMessage(null)} className="text-xs text-gray-600">Dismiss</button>
          </div>
        </div>
      )}

      {/* Profile Card */}
      <div className="card-glow p-6 space-y-6">
        <div className="flex items-center gap-5">
          <div className="w-16 h-16 rounded-2xl bg-gradient-to-br from-violet-600 to-cyan-600 flex items-center justify-center text-2xl text-white font-bold shadow-lg shadow-violet-500/20">
            {profile?.name?.[0]?.toUpperCase() || 'U'}
          </div>
          <div>
            <h3 className="text-lg font-bold text-white">{profile?.name}</h3>
            <p className="text-sm text-gray-500">{profile?.email}</p>
            <div className="flex gap-2 mt-1.5">
              <span className="badge badge-info text-[10px]">{profile?.role}</span>
              <span className={`badge text-[10px] ${profile?.is_active ? 'badge-success' : 'badge-error'}`}>
                {profile?.is_active ? 'Active' : 'Disabled'}
              </span>
            </div>
          </div>
        </div>

        <div className="h-px bg-white/[0.04]"></div>

        {editing ? (
          <div className="space-y-4">
            <div>
              <label className="block text-xs font-medium text-gray-500 mb-1.5">Name</label>
              <input value={form.name} onChange={e => setForm({...form, name: e.target.value})} className="input-dark" />
            </div>
            <div>
              <label className="block text-xs font-medium text-gray-500 mb-1.5">Email</label>
              <input value={form.email} onChange={e => setForm({...form, email: e.target.value})} className="input-dark" />
            </div>
            <div className="flex gap-2">
              <button onClick={handleSave} className="btn-glow text-sm">Save</button>
              <button onClick={() => setEditing(false)} className="text-sm text-gray-500 hover:text-gray-300">Cancel</button>
            </div>
          </div>
        ) : (
          <div className="space-y-3">
            <div className="flex justify-between items-center">
              <div>
                <p className="text-[10px] text-gray-600 uppercase">Name</p>
                <p className="text-sm text-white">{profile?.name}</p>
              </div>
              <button onClick={() => setEditing(true)} className="text-xs text-violet-400 hover:text-violet-300">Edit</button>
            </div>
            <div>
              <p className="text-[10px] text-gray-600 uppercase">Email</p>
              <p className="text-sm text-white">{profile?.email}</p>
            </div>
            <div>
              <p className="text-[10px] text-gray-600 uppercase">User ID</p>
              <p className="text-xs text-gray-500 font-mono">{profile?.id}</p>
            </div>
          </div>
        )}
      </div>

      {/* Password */}
      <div className="card p-6 space-y-4">
        <div className="flex items-center justify-between">
          <h3 className="text-sm font-semibold text-white">Security</h3>
          <button onClick={() => setShowPwForm(!showPwForm)} className="text-xs text-violet-400 hover:text-violet-300">
            Change Password
          </button>
        </div>
        {showPwForm && (
          <form onSubmit={handlePasswordChange} className="space-y-3">
            <input type="password" value={pwForm.current_password} onChange={e => setPwForm({...pwForm, current_password: e.target.value})}
              placeholder="Current password" required className="input-dark" />
            <input type="password" value={pwForm.new_password} onChange={e => setPwForm({...pwForm, new_password: e.target.value})}
              placeholder="New password (min 8 chars)" required minLength={8} className="input-dark" />
            <button type="submit" className="btn-glow text-sm">Update Password</button>
          </form>
        )}
      </div>
    </div>
  )
}
