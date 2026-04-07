import { useState, useEffect, useRef } from 'react'
import { useParams, useNavigate } from 'react-router-dom'
import { api } from '../lib/api'
import { pushToast } from '../components/ToastNotifications'

const STEP_ICONS = {
  task_started: '🚀',
  planning: '📋',
  context_loaded: '📚',
  runner_started: '⚡',
  runner_completed: '✨',
  agent_started: '🤖',
  agent_completed: '✅',
  agent_failed: '❌',
  audit_passed: '🛡️',
  audit_blocked: '🛑',
  pr_created: '🔗',
  task_completed: '🎉',
  task_failed: '💥',
  thinking: '🧠',
  code_generated: '💻',
  command: '⚙️',
  error: '⚠️',
  connected: '📡',
}

const AGENT_ICONS = {
  leader: '👑', backend: '⚙️', frontend: '🎨', qa: '🧪', auditor: '🛡️',
  devops: '🚀', security: '🔒', documentation: '📝',
}

const STATUS_COLORS = {
  pending: 'text-gray-500',
  in_progress: 'text-amber-400',
  review: 'text-violet-400',
  completed: 'text-emerald-400',
  failed: 'text-red-400',
}

export default function TaskDetail() {
  const { id } = useParams()
  const navigate = useNavigate()
  const [task, setTask] = useState(null)
  const [executions, setExecutions] = useState([])
  const [events, setEvents] = useState([])
  const [loading, setLoading] = useState(true)
  const [connected, setConnected] = useState(false)
  const [agentStates, setAgentStates] = useState({})
  const [projectAgents, setProjectAgents] = useState([])
  const [chatMessages, setChatMessages] = useState([])
  const [chatInput, setChatInput] = useState('')
  const [chatLoading, setChatLoading] = useState(false)
  const wsRef = useRef(null)
  const eventsEndRef = useRef(null)
  const chatEndRef = useRef(null)

  useEffect(() => {
    loadTask()
    connectWebSocket()
    return () => {
      if (wsRef.current) wsRef.current.close()
    }
  }, [id])

  useEffect(() => {
    eventsEndRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [events])

  const loadTask = async () => {
    setLoading(true)
    try {
      const [t, execs] = await Promise.all([
        api.getTask(id),
        api.getExecutions(id),
      ])
      setTask(t)
      setExecutions(execs)
      // Load project agents and chat history
      if (t?.project_id) {
        api.getProjectAgents(t.project_id).then(setProjectAgents).catch(() => {})
      }
      api.getTaskChat(id).then(setChatMessages).catch(() => {})
    } catch (e) {
      console.error('Failed to load task:', e)
    } finally {
      setLoading(false)
    }
  }

  const connectWebSocket = () => {
    const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:'
    const token = localStorage.getItem('token') || ''
    const wsUrl = `${protocol}//${window.location.hostname}:9000/api/v1/ws/tasks/${id}?token=${token}`

    try {
      const ws = new WebSocket(wsUrl)
      wsRef.current = ws

      ws.onopen = () => {
        setConnected(true)
        addEvent({ type: 'connected', message: 'Connected to live stream', timestamp: new Date().toISOString() })
      }

      ws.onmessage = (msg) => {
        try {
          const data = JSON.parse(msg.data)
          addEvent({ ...data, timestamp: new Date().toISOString() })

          // Push toast for key events
          if (['agent_started', 'agent_completed', 'agent_failed', 'task_completed', 'task_failed', 'error'].includes(data.type)) {
            const msg = data.message || data.summary || data.error || data.type
            pushToast(data.type, data.agent ? `${data.agent}: ${msg}` : msg)
          }

          // Update task status based on events
          if (data.type === 'task_completed') {
            setTask(prev => prev ? { ...prev, status: 'review' } : prev)
            loadTask() // Reload to get session_id
          } else if (data.type === 'task_failed') {
            setTask(prev => prev ? { ...prev, status: 'failed' } : prev)
          } else if (data.type === 'agent_started') {
            setTask(prev => prev ? { ...prev, status: 'in_progress' } : prev)
            if (data.agent) {
              setAgentStates(prev => ({
                ...prev,
                [data.agent]: { status: 'working', message: data.message || '', files: prev[data.agent]?.files || [] }
              }))
            }
          } else if (data.type === 'agent_completed' && data.agent) {
            setAgentStates(prev => ({
              ...prev,
              [data.agent]: { ...prev[data.agent], status: 'done', message: data.summary || '' }
            }))
          } else if (data.type === 'agent_failed' && data.agent) {
            setAgentStates(prev => ({
              ...prev,
              [data.agent]: { ...prev[data.agent], status: 'failed', message: data.error || '' }
            }))
          } else if (data.type === 'code_generated' && data.message) {
            // Track files being modified
            const file = data.message.replace('Editing: ', '').replace('Creating: ', '')
            setAgentStates(prev => {
              const active = Object.entries(prev).find(([, v]) => v.status === 'working')
              if (active) {
                const [name, state] = active
                const files = [...(state.files || []), file].filter((f, i, a) => a.indexOf(f) === i)
                return { ...prev, [name]: { ...state, files } }
              }
              return prev
            })
          }

          // Refresh executions on agent events
          if (['agent_completed', 'agent_failed', 'task_completed'].includes(data.type)) {
            api.getExecutions(id).then(setExecutions).catch(() => {})
          }
        } catch {}
      }

      ws.onclose = () => {
        setConnected(false)
        // Reconnect after 3s
        setTimeout(() => {
          if (wsRef.current === ws) connectWebSocket()
        }, 3000)
      }

      ws.onerror = () => setConnected(false)
    } catch {
      setConnected(false)
    }
  }

  const addEvent = (event) => {
    setEvents(prev => [...prev, event])
  }

  // Build agent label from project agents (dynamic, not hardcoded)
  const getAgentLabel = (name) => {
    if (!name) return '🤖 Agent'
    const pa = projectAgents.find(a => a.agent_type === name)
    const icon = AGENT_ICONS[name] || '🤖'
    const label = pa ? name.charAt(0).toUpperCase() + name.slice(1) : name.charAt(0).toUpperCase() + name.slice(1)
    const role = pa?.role === 'leader' ? ' (Leader)' : ''
    return `${icon} ${label}${role}`
  }

  const [starting, setStarting] = useState(false)
  const [showStartMenu, setShowStartMenu] = useState(false)
  const [responseText, setResponseText] = useState('')
  const [responding, setResponding] = useState(false)
  const [feedbackText, setFeedbackText] = useState('')
  const [reviewing, setReviewing] = useState(false)

  const handleStart = async (mode = 'terminal') => {
    setStarting(true)
    setShowStartMenu(false)
    try {
      await api.startTask(id, mode)
      setTask(prev => prev ? { ...prev, status: 'in_progress' } : prev)
      const modeLabel = mode === 'terminal' ? 'Code Runner (terminal)' : 'API analysis only'
      addEvent({ type: 'task_started', message: `Task sent to worker — mode: ${modeLabel}`, timestamp: new Date().toISOString() })
    } catch (e) {
      addEvent({ type: 'error', message: e.message, timestamp: new Date().toISOString() })
    } finally {
      setStarting(false)
    }
  }

  const handleResume = async () => {
    setStarting(true)
    try {
      await api.startTask(id, 'terminal')
      setTask(prev => prev ? { ...prev, status: 'in_progress', session_status: 'active' } : prev)
      addEvent({ type: 'task_started', message: 'Resuming session...', timestamp: new Date().toISOString() })
    } catch (e) {
      addEvent({ type: 'error', message: e.message, timestamp: new Date().toISOString() })
    } finally {
      setStarting(false)
    }
  }

  const handleRespond = async () => {
    if (!responseText.trim()) return
    setResponding(true)
    try {
      await api.respondToTask(id, responseText)
      addEvent({ type: 'thinking', message: `You: ${responseText}`, timestamp: new Date().toISOString() })
      setResponseText('')
      setTask(prev => prev ? { ...prev, session_status: 'active' } : prev)
    } catch (e) {
      addEvent({ type: 'error', message: e.message, timestamp: new Date().toISOString() })
    } finally {
      setResponding(false)
    }
  }

  const handleSendChat = async () => {
    if (!chatInput.trim()) return
    setChatLoading(true)
    const userMsg = { role: 'user', content: chatInput, created_at: new Date().toISOString() }
    setChatMessages(prev => [...prev, userMsg])
    setChatInput('')
    try {
      const reply = await api.sendTaskChat(id, chatInput)
      setChatMessages(prev => [...prev, reply])
    } catch (e) {
      setChatMessages(prev => [...prev, { role: 'assistant', content: `Error: ${e.message}`, created_at: new Date().toISOString() }])
    } finally {
      setChatLoading(false)
      setTimeout(() => chatEndRef.current?.scrollIntoView({ behavior: 'smooth' }), 100)
    }
  }

  const handleReview = async (action) => {
    setReviewing(true)
    try {
      const result = await api.reviewTask(id, action, feedbackText)
      if (action === 'approve') {
        setTask(prev => prev ? { ...prev, status: 'completed', session_status: 'closed' } : prev)
        addEvent({ type: 'task_completed', message: 'Task approved!', timestamp: new Date().toISOString() })
        pushToast('success', 'Task approved and completed')
      } else {
        setTask(prev => prev ? { ...prev, status: 'in_progress', session_status: 'active' } : prev)
        addEvent({ type: 'task_started', message: `Changes requested: ${feedbackText}`, timestamp: new Date().toISOString() })
        pushToast('info', 'Feedback sent, task resumed')
        setFeedbackText('')
      }
    } catch (e) {
      addEvent({ type: 'error', message: e.message, timestamp: new Date().toISOString() })
    } finally {
      setReviewing(false)
    }
  }

  if (loading) return (
    <div className="flex items-center justify-center h-64">
      <div className="w-6 h-6 border-2 border-violet-500/30 border-t-violet-500 rounded-full animate-spin"></div>
    </div>
  )

  if (!task) return (
    <div className="text-center py-20">
      <p className="text-gray-500">Task not found</p>
      <button onClick={() => navigate('/tasks')} className="mt-4 text-sm text-violet-400">Back to Tasks</button>
    </div>
  )

  const formatTime = (ts) => {
    if (!ts) return ''
    return new Date(ts).toLocaleTimeString()
  }

  return (
    <div className="space-y-6 max-w-5xl">
      {/* Header */}
      <div className="flex items-center gap-4">
        <button onClick={() => navigate('/tasks')} className="text-gray-600 hover:text-gray-300">
          <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M15 19l-7-7 7-7" />
          </svg>
        </button>
        <div className="flex-1">
          <h2 className="text-xl font-bold text-white">{task.title}</h2>
          {task.description && <p className="text-sm text-gray-500 mt-0.5">{task.description}</p>}
        </div>
        <div className="flex items-center gap-3">
          {/* Review panel */}
          {task.status === 'review' && (
            <div className="flex items-center gap-2">
              <button onClick={() => handleReview('approve')} disabled={reviewing}
                className="px-4 py-2.5 bg-gradient-to-r from-emerald-600 to-emerald-500 text-white rounded-xl font-medium text-sm shadow-lg transition-all disabled:opacity-50 flex items-center gap-2">
                {reviewing ? <span className="w-3 h-3 border-2 border-white/30 border-t-white rounded-full animate-spin"></span> : <span>✓</span>}
                Approve
              </button>
              <button onClick={() => handleReview('request_changes')} disabled={reviewing}
                className="px-4 py-2.5 bg-white/[0.03] border border-amber-500/20 text-amber-400 rounded-xl font-medium text-sm hover:bg-amber-500/5 transition-all disabled:opacity-50">
                Request Changes
              </button>
            </div>
          )}
          {/* Resume button for completed/failed tasks with session */}
          {['completed', 'failed'].includes(task.status) && task.session_id && (
            <button onClick={handleResume} disabled={starting}
              className="px-4 py-2.5 bg-gradient-to-r from-violet-600 to-violet-500 text-white rounded-xl font-medium text-sm shadow-lg transition-all disabled:opacity-50 flex items-center gap-2">
              {starting ? <span className="w-3 h-3 border-2 border-white/30 border-t-white rounded-full animate-spin"></span> : <span>↻</span>}
              Resume Session
            </button>
          )}
          {task.status === 'pending' && (
            <div className="relative">
              <div className="flex">
                <button onClick={() => handleStart('terminal')} disabled={starting}
                  className="px-4 py-2.5 bg-gradient-to-r from-emerald-600 to-emerald-500 text-white rounded-l-xl font-medium text-sm shadow-lg shadow-emerald-500/20 hover:shadow-emerald-500/30 transition-all disabled:opacity-50 flex items-center gap-2">
                  {starting ? (
                    <><span className="w-3 h-3 border-2 border-white/30 border-t-white rounded-full animate-spin"></span> Sending...</>
                  ) : (
                    <><span>▶</span> Start</>
                  )}
                </button>
                <button onClick={() => setShowStartMenu(!showStartMenu)}
                  className="px-2 py-2.5 bg-emerald-700 text-white rounded-r-xl border-l border-emerald-500/30 hover:bg-emerald-600 transition-all">
                  <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M19 9l-7 7-7-7" />
                  </svg>
                </button>
              </div>
              {showStartMenu && (
                <>
                  <div className="fixed inset-0 z-10" onClick={() => setShowStartMenu(false)}></div>
                  <div className="absolute right-0 top-12 z-20 w-64 py-1 bg-[#16161f] border border-white/[0.08] rounded-xl shadow-xl shadow-black/40">
                    <button onClick={() => handleStart('terminal')}
                      className="w-full text-left px-4 py-3 hover:bg-white/[0.04] transition-colors">
                      <div className="flex items-center gap-3">
                        <span className="text-lg">🖥️</span>
                        <div>
                          <p className="text-sm text-white font-medium">Terminal (Code Runner)</p>
                          <p className="text-[10px] text-gray-500">Claude Code ejecuta en tu repo. Modifica archivos, hace commits.</p>
                        </div>
                      </div>
                    </button>
                    <button onClick={() => handleStart('api')}
                      className="w-full text-left px-4 py-3 hover:bg-white/[0.04] transition-colors">
                      <div className="flex items-center gap-3">
                        <span className="text-lg">🌐</span>
                        <div>
                          <p className="text-sm text-white font-medium">API (Analysis Only)</p>
                          <p className="text-[10px] text-gray-500">Solo analiza y planifica. No modifica archivos.</p>
                        </div>
                      </div>
                    </button>
                  </div>
                </>
              )}
            </div>
          )}
          <span className={`badge text-[10px] ${
            task.priority === 'critical' ? 'badge-error' :
            task.priority === 'high' ? 'badge-warning' :
            task.priority === 'medium' ? 'badge-info' : 'badge-neutral'
          }`}>{task.priority}</span>
          <span className={`badge text-[10px] ${
            task.status === 'completed' ? 'badge-success' :
            task.status === 'in_progress' ? 'badge-warning' :
            task.status === 'failed' ? 'badge-error' : 'badge-neutral'
          }`}>{task.status}</span>
        </div>
      </div>

      <div className="grid grid-cols-3 gap-6">
        {/* Left: Live Timeline */}
        <div className="col-span-2 space-y-4">
          {/* Chat — planning conversation */}
          <div className="card p-4">
            <h3 className="text-sm font-semibold text-white mb-3 flex items-center gap-2">
              💬 Task Chat
              {chatMessages.length > 0 && <span className="text-xs text-gray-600">({chatMessages.length} messages)</span>}
            </h3>

            <div className="max-h-64 overflow-y-auto space-y-3 mb-3">
              {chatMessages.length === 0 && !chatLoading && (
                <p className="text-xs text-gray-600 text-center py-4">Ask the Leader to analyze this task, clarify requirements, or plan the execution.</p>
              )}
              {chatMessages.map((msg, i) => (
                <div key={msg.id || i} className={`flex ${msg.role === 'user' ? 'justify-end' : 'justify-start'}`}>
                  <div className={`max-w-[85%] px-3 py-2 rounded-xl text-xs ${
                    msg.role === 'user'
                      ? 'bg-violet-500/10 text-violet-300 border border-violet-500/15'
                      : 'bg-white/[0.03] text-gray-300 border border-white/[0.06]'
                  }`}>
                    {msg.role === 'assistant' && <span className="text-[10px] text-violet-400 font-medium block mb-1">👑 Leader</span>}
                    <p className="whitespace-pre-wrap leading-relaxed">{msg.content}</p>
                    {msg.metadata_?.rag_files?.length > 0 && (
                      <div className="mt-2 flex flex-wrap gap-1">
                        {msg.metadata_.rag_files.slice(0, 5).map(f => (
                          <span key={f} className="text-[9px] text-cyan-400 bg-cyan-500/10 px-1.5 py-0.5 rounded font-mono">{f.split('/').pop()}</span>
                        ))}
                      </div>
                    )}
                  </div>
                </div>
              ))}
              {chatLoading && (
                <div className="flex items-center gap-2 text-xs text-gray-500">
                  <div className="w-3 h-3 border border-violet-500/30 border-t-violet-500 rounded-full animate-spin"></div>
                  Leader is thinking...
                </div>
              )}
              <div ref={chatEndRef} />
            </div>

            <div className="flex gap-2">
              <input value={chatInput} onChange={e => setChatInput(e.target.value)}
                onKeyDown={e => e.key === 'Enter' && !e.shiftKey && handleSendChat()}
                placeholder="Ask about the task, clarify requirements..."
                disabled={chatLoading}
                className="flex-1 px-3 py-2 bg-white/[0.03] border border-white/[0.06] rounded-lg text-xs text-gray-300 placeholder-gray-600 focus:outline-none focus:ring-1 focus:ring-violet-500/25 disabled:opacity-50" />
              <button onClick={handleSendChat} disabled={chatLoading || !chatInput.trim()}
                className="px-3 py-2 bg-violet-500/10 border border-violet-500/15 rounded-lg text-violet-400 text-xs hover:bg-violet-500/20 disabled:opacity-50">
                Send
              </button>
            </div>
          </div>

          {/* Connection status */}
          <div className="flex items-center gap-2">
            <div className={`w-2 h-2 rounded-full ${connected ? 'bg-emerald-500 animate-pulse' : 'bg-gray-600'}`}></div>
            <span className="text-xs text-gray-500">{connected ? 'Live streaming' : 'Connecting...'}</span>
          </div>

          {/* Timeline */}
          <div className="card p-5 min-h-[400px] max-h-[600px] overflow-y-auto">
            {events.length === 0 && executions.length === 0 ? (
              <div className="flex flex-col items-center justify-center h-64 text-center">
                <div className="text-4xl mb-3 opacity-20">⏳</div>
                <p className="text-sm text-gray-500">Waiting for execution to start...</p>
                <p className="text-xs text-gray-700 mt-1">Make sure a worker is connected: <code className="text-violet-400">agentforge connect</code></p>
              </div>
            ) : (
              <div className="space-y-0">
                {/* Historical executions */}
                {executions.map(exec => (
                  <div key={exec.id} className="flex gap-3 py-3 border-b border-white/[0.03]">
                    <div className="flex flex-col items-center">
                      <span className="text-lg">{exec.status === 'completed' ? '✅' : exec.status === 'failed' ? '❌' : '🔄'}</span>
                      <div className="w-px flex-1 bg-white/[0.06] mt-1"></div>
                    </div>
                    <div className="flex-1">
                      <div className="flex items-center justify-between">
                        <p className="text-sm text-white font-medium capitalize">{exec.agent_type} Agent</p>
                        <span className={`badge text-[9px] ${
                          exec.status === 'completed' ? 'badge-success' :
                          exec.status === 'failed' ? 'badge-error' : 'badge-warning'
                        }`}>{exec.status}</span>
                      </div>
                      {exec.output_data?.summary && (
                        <p className="text-xs text-gray-500 mt-1">{exec.output_data.summary}</p>
                      )}
                      {exec.error_message && (
                        <p className="text-xs text-red-400/80 mt-1">{exec.error_message}</p>
                      )}
                      {exec.tokens_used > 0 && (
                        <span className="text-[10px] text-gray-700 mt-1 block">{exec.tokens_used.toLocaleString()} tokens</span>
                      )}
                    </div>
                  </div>
                ))}

                {/* Live events */}
                {events.map((event, i) => (
                  <div key={i} className={`flex gap-3 py-3 ${i < events.length - 1 ? 'border-b border-white/[0.03]' : ''}`}>
                    <div className="flex flex-col items-center">
                      <span className="text-lg">{STEP_ICONS[event.type] || '📌'}</span>
                      {i < events.length - 1 && <div className="w-px flex-1 bg-white/[0.06] mt-1"></div>}
                    </div>
                    <div className="flex-1">
                      <div className="flex items-center justify-between">
                        <p className="text-sm text-white font-medium">
                          {event.type === 'connected' ? 'Live Stream Connected' :
                           event.type === 'agent_started' ? `${getAgentLabel(event.agent)} Started` :
                           event.type === 'agent_completed' ? `${getAgentLabel(event.agent)} Completed` :
                           event.type === 'agent_failed' ? `${getAgentLabel(event.agent)} Failed` :
                           event.type === 'planning' ? '📋 Planning' :
                           event.type === 'context_loaded' ? '📚 Context Loaded' :
                           event.type === 'runner_started' ? '⚡ Code Runner' :
                           event.type === 'runner_completed' ? '✨ Execution Complete' :
                           event.type === 'thinking' ? '🧠 Thinking' :
                           event.type === 'code_generated' ? '💻 Code Change' :
                           event.type === 'command' ? '⚙️ Command' :
                           event.type === 'task_completed' ? '🎉 Task Completed' :
                           event.type === 'task_failed' ? '💥 Task Failed' :
                           event.type}
                        </p>
                        <span className="text-[10px] text-gray-700">{formatTime(event.timestamp)}</span>
                      </div>
                      {event.message && <p className="text-xs text-gray-500 mt-0.5">{event.message}</p>}
                      {event.summary && <p className="text-xs text-gray-500 mt-0.5">{event.summary}</p>}
                      {event.title && event.type !== 'connected' && <p className="text-xs text-gray-600 mt-0.5">{event.title}</p>}
                      {event.error && <p className="text-xs text-red-400/80 mt-0.5">{event.error}</p>}
                      {event.pr_url && <a href={event.pr_url} target="_blank" rel="noopener noreferrer" className="text-xs text-violet-400 mt-0.5 block">View PR →</a>}
                      {event.tokens > 0 && <span className="text-[10px] text-gray-700">{event.tokens.toLocaleString()} tokens</span>}
                      {event.code && (
                        <pre className="mt-2 p-3 bg-[#0d0d14] border border-white/[0.06] rounded-lg text-[10px] text-gray-400 font-mono overflow-x-auto max-h-40">{event.code}</pre>
                      )}
                    </div>
                  </div>
                ))}

                {/* Active spinner */}
                {task.status === 'in_progress' && task.session_status !== 'waiting_input' && (
                  <div className="flex gap-3 py-3">
                    <div className="flex flex-col items-center">
                      <div className="w-5 h-5 border-2 border-violet-500/30 border-t-violet-500 rounded-full animate-spin"></div>
                    </div>
                    <p className="text-xs text-gray-500 mt-0.5">Processing...</p>
                  </div>
                )}

                {/* Review panel inline */}
                {task.status === 'review' && (
                  <div className="mt-4 p-4 bg-violet-500/5 border border-violet-500/20 rounded-xl space-y-3">
                    <p className="text-xs text-violet-400 font-medium">Ready for review — check the changes and approve or request modifications</p>
                    <textarea value={feedbackText} onChange={e => setFeedbackText(e.target.value)}
                      rows={3} placeholder="Feedback (optional for approve, required for changes)..."
                      className="input-dark text-sm resize-none" />
                    <div className="flex gap-2">
                      <button onClick={() => handleReview('approve')} disabled={reviewing}
                        className="px-4 py-2 bg-emerald-500/10 border border-emerald-500/20 rounded-xl text-emerald-400 text-sm hover:bg-emerald-500/20 disabled:opacity-50">
                        ✓ Approve &amp; Complete
                      </button>
                      <button onClick={() => handleReview('request_changes')} disabled={reviewing || !feedbackText.trim()}
                        className="px-4 py-2 bg-amber-500/10 border border-amber-500/20 rounded-xl text-amber-400 text-sm hover:bg-amber-500/20 disabled:opacity-50">
                        ↻ Request Changes
                      </button>
                    </div>
                  </div>
                )}

                {/* Input request — Claude needs a response */}
                {task.session_status === 'waiting_input' && (
                  <div className="mt-4 p-4 bg-amber-500/5 border border-amber-500/20 rounded-xl">
                    <p className="text-xs text-amber-400 font-medium mb-2">Claude is waiting for your response</p>
                    <div className="flex gap-2">
                      <input value={responseText} onChange={e => setResponseText(e.target.value)}
                        onKeyDown={e => e.key === 'Enter' && handleRespond()}
                        placeholder="Type your response..." className="flex-1 input-dark text-sm" />
                      <button onClick={handleRespond} disabled={responding || !responseText.trim()}
                        className="px-4 py-2 bg-amber-500/10 border border-amber-500/20 rounded-xl text-amber-400 text-sm hover:bg-amber-500/20 disabled:opacity-50">
                        {responding ? '...' : 'Send'}
                      </button>
                    </div>
                  </div>
                )}

                <div ref={eventsEndRef} />
              </div>
            )}
          </div>
        </div>

        {/* Right: Task Info */}
        <div className="space-y-4">
          <div className="card p-5 space-y-4">
            <h3 className="text-sm font-semibold text-white">Task Info</h3>
            <div className="space-y-3 text-xs">
              <div className="flex justify-between">
                <span className="text-gray-500">Status</span>
                <span className={STATUS_COLORS[task.status] || 'text-gray-400'}>{task.status}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-gray-500">Priority</span>
                <span className="text-gray-300">{task.priority}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-gray-500">Source</span>
                <span className="text-gray-300">{task.source}</span>
              </div>
              {task.total_tokens > 0 && (
                <div className="flex justify-between">
                  <span className="text-gray-500">Tokens Used</span>
                  <span className="text-gray-300">{task.total_tokens.toLocaleString()}</span>
                </div>
              )}
              {task.branch_name && (
                <div className="flex justify-between">
                  <span className="text-gray-500">Branch</span>
                  <span className="text-violet-400 font-mono">{task.branch_name}</span>
                </div>
              )}
            </div>
            {task.session_id && (
              <div className="flex justify-between">
                <span className="text-gray-500">Session</span>
                <span className={`${
                  task.session_status === 'active' ? 'text-violet-400' :
                  task.session_status === 'waiting_input' ? 'text-amber-400' :
                  task.session_status === 'paused' ? 'text-gray-400' :
                  'text-gray-600'
                }`}>{task.session_status}</span>
              </div>
            )}
            {task.pr_url && (
              <a href={task.pr_url} target="_blank" rel="noopener noreferrer" className="btn-glow text-xs w-full text-center block">View Pull Request →</a>
            )}
            {task.error_message && (
              <div className="p-3 bg-red-500/5 border border-red-500/15 rounded-xl">
                <p className="text-[10px] text-red-400">{task.error_message}</p>
              </div>
            )}
          </div>

          <div className="card p-5 space-y-3">
            <h3 className="text-sm font-semibold text-white">Agent Team ({projectAgents.length})</h3>
            {projectAgents.length === 0 && Object.keys(agentStates).length === 0 ? (
              <p className="text-xs text-gray-600">Waiting for agents to activate...</p>
            ) : (
              <div className="space-y-2">
                {/* Show all project agents, merge with live state */}
                {(projectAgents.length > 0
                  ? projectAgents
                      .filter(pa => pa.is_active)
                      .map(pa => ({ name: pa.agent_type, role: pa.role, ...(agentStates[pa.agent_type] || { status: 'idle' }) }))
                  : Object.entries(agentStates).map(([name, state]) => ({ name, ...state }))
                ).map(({ name, role, ...state }) => (
                  <div key={name} className={`p-3 rounded-xl border transition-all ${
                    role === 'leader' ? 'border-l-2 border-l-violet-500 ' : ''
                  }${
                    state.status === 'working' ? 'bg-violet-500/5 border-violet-500/20' :
                    state.status === 'done' ? 'bg-emerald-500/5 border-emerald-500/15' :
                    state.status === 'failed' ? 'bg-red-500/5 border-red-500/15' :
                    'bg-white/[0.02] border-white/[0.06]'
                  }`}>
                    <div className="flex items-center gap-2 mb-1">
                      <span className={`w-2 h-2 rounded-full ${
                        state.status === 'working' ? 'bg-violet-500 animate-pulse' :
                        state.status === 'done' ? 'bg-emerald-500' :
                        state.status === 'failed' ? 'bg-red-500' : 'bg-gray-600'
                      }`}></span>
                      <span className="text-xs text-white font-medium">{getAgentLabel(name)}</span>
                      <span className={`text-[9px] ml-auto ${
                        state.status === 'working' ? 'text-violet-400' :
                        state.status === 'done' ? 'text-emerald-400' :
                        state.status === 'failed' ? 'text-red-400' : 'text-gray-600'
                      }`}>{state.status === 'idle' ? 'standby' : state.status}</span>
                    </div>
                    {state.message && <p className="text-[10px] text-gray-500 truncate">{state.message}</p>}
                    {state.files?.length > 0 && (
                      <div className="mt-1.5 flex flex-wrap gap-1">
                        {state.files.map(f => (
                          <span key={f} className="text-[9px] text-violet-400 bg-violet-500/10 px-1.5 py-0.5 rounded font-mono">{f.split('/').pop()}</span>
                        ))}
                      </div>
                    )}
                  </div>
                ))}
                {executions.filter(e => !agentStates[e.agent_type]).map(exec => (
                  <div key={exec.id} className="flex items-center justify-between py-1.5">
                    <div className="flex items-center gap-2">
                      <span className={`w-2 h-2 rounded-full ${
                        exec.status === 'completed' ? 'bg-emerald-500' :
                        exec.status === 'failed' ? 'bg-red-500' : 'bg-amber-500'
                      }`}></span>
                      <span className="text-xs text-gray-300 capitalize">{exec.agent_type}</span>
                    </div>
                    <span className="text-[10px] text-gray-600">{exec.tokens_used > 0 ? `${exec.tokens_used} tok` : ''}</span>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  )
}
