import { useState, useEffect } from 'react'
import { useSearchParams, useNavigate } from 'react-router-dom'

export default function CliAuthorize() {
  const [searchParams] = useSearchParams()
  const navigate = useNavigate()
  const code = searchParams.get('code')
  const [status, setStatus] = useState('verifying') // verifying | ready | approved | error | expired
  const [expiresIn, setExpiresIn] = useState(0)

  useEffect(() => {
    if (!code) { setStatus('error'); return }
    verifyCode()
  }, [code])

  const verifyCode = async () => {
    try {
      const token = localStorage.getItem('token')
      const res = await fetch(`/api/v1/cli/auth/verify?code=${code}`, {
        headers: { Authorization: `Bearer ${token}` },
      })
      if (!res.ok) { setStatus('expired'); return }
      const data = await res.json()
      if (data.status === 'pending') {
        setStatus('ready')
        setExpiresIn(data.expires_in)
      } else {
        setStatus('expired')
      }
    } catch {
      setStatus('error')
    }
  }

  const handleApprove = async () => {
    const token = localStorage.getItem('token')
    const user = JSON.parse(localStorage.getItem('user') || '{}')
    try {
      const res = await fetch('/api/v1/cli/auth/approve', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` },
        body: JSON.stringify({
          code,
          token,
          user_id: user.id || '',
          role: user.role || 'viewer',
        }),
      })
      if (res.ok) {
        setStatus('approved')
      } else {
        setStatus('error')
      }
    } catch {
      setStatus('error')
    }
  }

  const handleDeny = () => {
    navigate('/')
  }

  if (!code) return (
    <div className="flex items-center justify-center h-[60vh]">
      <div className="text-center">
        <p className="text-red-400">Missing authorization code.</p>
        <button onClick={() => navigate('/')} className="mt-4 text-sm text-violet-400">Back to Dashboard</button>
      </div>
    </div>
  )

  return (
    <div className="flex items-center justify-center h-[60vh]">
      <div className="card p-8 max-w-md w-full text-center space-y-6">
        <div className="w-16 h-16 mx-auto rounded-2xl bg-gradient-to-br from-violet-600 to-cyan-600 flex items-center justify-center text-2xl shadow-lg shadow-violet-500/20">
          🖥️
        </div>

        {status === 'verifying' && (
          <>
            <h2 className="text-lg font-bold text-white">Verifying...</h2>
            <div className="w-6 h-6 mx-auto border-2 border-violet-500/30 border-t-violet-500 rounded-full animate-spin"></div>
          </>
        )}

        {status === 'ready' && (
          <>
            <h2 className="text-lg font-bold text-white">Authorize CLI Access</h2>
            <p className="text-sm text-gray-500">
              The AgentForge CLI on your machine is requesting access to your account.
            </p>

            <div className="bg-[#0d0d14] border border-white/[0.08] rounded-xl px-6 py-4">
              <p className="text-[10px] text-gray-600 uppercase tracking-wider mb-2">Authorization Code</p>
              <p className="text-2xl font-mono font-bold text-cyan-400 tracking-widest">{code}</p>
            </div>

            <p className="text-xs text-gray-600">
              Make sure this code matches the one shown in your terminal.
              {expiresIn > 0 && <span className="text-gray-700"> Expires in {Math.floor(expiresIn / 60)}:{String(expiresIn % 60).padStart(2, '0')}.</span>}
            </p>

            <div className="flex gap-3 justify-center">
              <button onClick={handleApprove}
                className="px-6 py-3 bg-gradient-to-r from-emerald-600 to-emerald-500 text-white rounded-xl font-medium text-sm shadow-lg shadow-emerald-500/20 hover:shadow-emerald-500/30 transition-all">
                Approve
              </button>
              <button onClick={handleDeny}
                className="px-6 py-3 bg-white/[0.03] border border-white/[0.08] text-gray-400 rounded-xl text-sm hover:text-red-400 hover:border-red-500/20 transition-all">
                Deny
              </button>
            </div>
          </>
        )}

        {status === 'approved' && (
          <>
            <div className="text-5xl">✅</div>
            <h2 className="text-lg font-bold text-emerald-400">CLI Authorized!</h2>
            <p className="text-sm text-gray-500">
              You can close this page. The CLI is now connected to your account.
            </p>
            <button onClick={() => navigate('/')} className="text-sm text-violet-400 hover:text-violet-300">
              Back to Dashboard
            </button>
          </>
        )}

        {status === 'expired' && (
          <>
            <div className="text-5xl opacity-30">⏰</div>
            <h2 className="text-lg font-bold text-gray-400">Code Expired</h2>
            <p className="text-sm text-gray-600">Run <code className="text-violet-400">agentforge login</code> again to get a new code.</p>
            <button onClick={() => navigate('/')} className="text-sm text-violet-400 hover:text-violet-300">Back to Dashboard</button>
          </>
        )}

        {status === 'error' && (
          <>
            <div className="text-5xl opacity-30">❌</div>
            <h2 className="text-lg font-bold text-red-400">Error</h2>
            <p className="text-sm text-gray-600">Something went wrong. Try running <code className="text-violet-400">agentforge login</code> again.</p>
            <button onClick={() => navigate('/')} className="text-sm text-violet-400 hover:text-violet-300">Back to Dashboard</button>
          </>
        )}
      </div>
    </div>
  )
}
