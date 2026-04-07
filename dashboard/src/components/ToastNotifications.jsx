import { useState, useEffect, useCallback } from 'react'

const TOAST_ICONS = {
  agent_started: '🤖',
  agent_completed: '✅',
  agent_failed: '❌',
  task_started: '🚀',
  task_completed: '🎉',
  task_failed: '💥',
  runner_started: '⚡',
  code_generated: '💻',
  error: '⚠️',
  scan_completed: '📡',
  info: '💬',
  success: '✅',
}

let _addToast = null

// Global function to push toasts from anywhere
export function pushToast(type, message, duration = 5000) {
  if (_addToast) _addToast({ type, message, duration, id: Date.now() })
}

export default function ToastNotifications() {
  const [toasts, setToasts] = useState([])

  const addToast = useCallback((toast) => {
    setToasts(prev => [...prev.slice(-4), toast]) // Keep max 5
    setTimeout(() => {
      setToasts(prev => prev.filter(t => t.id !== toast.id))
    }, toast.duration || 5000)
  }, [])

  useEffect(() => {
    _addToast = addToast

    // Listen for notification events from WebSocket
    const handleNotification = (e) => {
      if (e.detail) addToast(e.detail)
    }
    window.addEventListener('agentforge-toast', handleNotification)
    return () => {
      _addToast = null
      window.removeEventListener('agentforge-toast', handleNotification)
    }
  }, [addToast])

  // Poll unread notifications
  useEffect(() => {
    const checkNotifications = async () => {
      try {
        const token = localStorage.getItem('token')
        if (!token) return
        const res = await fetch('/api/v1/notifications/?unread_only=true&limit=1', {
          headers: { Authorization: `Bearer ${token}` },
        })
        if (res.ok) {
          const notifs = await res.json()
          for (const n of notifs) {
            if (!toasts.find(t => t.notifId === n.id)) {
              addToast({
                type: n.type,
                message: `${n.title}: ${n.message}`,
                duration: 6000,
                id: Date.now(),
                notifId: n.id,
              })
            }
          }
        }
      } catch {}
    }

    const interval = setInterval(checkNotifications, 30000)
    return () => clearInterval(interval)
  }, [addToast, toasts])

  if (toasts.length === 0) return null

  return (
    <div className="fixed bottom-4 right-4 z-50 space-y-2 max-w-sm">
      {toasts.map(toast => (
        <div key={toast.id}
          className={`flex items-start gap-3 px-4 py-3 rounded-xl border shadow-xl backdrop-blur-sm animate-slide-up ${
            toast.type === 'error' || toast.type === 'task_failed' || toast.type === 'agent_failed'
              ? 'bg-red-500/10 border-red-500/20 shadow-red-500/10'
              : toast.type === 'task_completed' || toast.type === 'agent_completed' || toast.type === 'success'
              ? 'bg-emerald-500/10 border-emerald-500/20 shadow-emerald-500/10'
              : 'bg-[#16161f] border-white/[0.08] shadow-black/20'
          }`}>
          <span className="text-lg mt-0.5">{TOAST_ICONS[toast.type] || '💬'}</span>
          <div className="flex-1 min-w-0">
            <p className="text-xs text-white font-medium truncate">{toast.message}</p>
          </div>
          <button onClick={() => setToasts(prev => prev.filter(t => t.id !== toast.id))}
            className="text-gray-600 hover:text-gray-400 text-xs mt-0.5">✕</button>
        </div>
      ))}
    </div>
  )
}
