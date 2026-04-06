import { useState, useRef } from 'react'
import Editor from '@monaco-editor/react'
import { api } from '../lib/api'
import { useApi } from '../hooks/useApi'

export default function FileBrowser() {
  const { data: projects } = useApi(api.getProjects)
  const [selectedRepo, setSelectedRepo] = useState(null)
  const [currentPath, setCurrentPath] = useState('/')
  const [files, setFiles] = useState([])
  const [fileContent, setFileContent] = useState(null)
  const [modified, setModified] = useState(false)
  const [chatOpen, setChatOpen] = useState(false)
  const [chatInput, setChatInput] = useState('')
  const [chatMessages, setChatMessages] = useState([])
  const [chatLoading, setChatLoading] = useState(false)
  const editorRef = useRef(null)

  const loadFiles = async (repoId, path) => {
    const data = await api.getFiles(repoId, path)
    setFiles(data); setCurrentPath(path); setFileContent(null)
  }
  const openFile = async (repoId, path) => {
    const data = await api.getFileContent(repoId, path)
    setFileContent(data); setModified(false)
  }
  const saveFile = async () => {
    if (!selectedRepo || !fileContent) return
    await api.saveFileContent(selectedRepo, fileContent.path, fileContent.content)
    setModified(false)
  }
  const navigate = (entry) => {
    if (entry.is_dir) loadFiles(selectedRepo, entry.path)
    else openFile(selectedRepo, entry.path)
  }

  // AI Autocomplete (Ctrl+Space)
  const triggerAiComplete = async () => {
    if (!editorRef.current || !fileContent) return
    const editor = editorRef.current
    const pos = editor.getPosition()
    const model = editor.getModel()
    const before = model.getValueInRange({ startLineNumber: 1, startColumn: 1, endLineNumber: pos.lineNumber, endColumn: pos.column })
    const after = model.getValueInRange({ startLineNumber: pos.lineNumber, startColumn: pos.column, endLineNumber: model.getLineCount(), endColumn: model.getLineMaxColumn(model.getLineCount()) })
    try {
      const res = await fetch('/api/v1/ai/complete', { method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ code: before, suffix: after, language: fileContent.language, file_path: fileContent.path }) })
      const data = await res.json()
      if (data.suggestion) {
        editor.executeEdits('ai-complete', [{ range: { startLineNumber: pos.lineNumber, startColumn: pos.column, endLineNumber: pos.lineNumber, endColumn: pos.column }, text: data.suggestion }])
        setModified(true)
      }
    } catch (e) { console.error('AI complete failed:', e) }
  }

  // AI Chat
  const sendChat = async () => {
    if (!chatInput.trim() || !fileContent) return
    const userMsg = chatInput; setChatInput('')
    setChatMessages(prev => [...prev, { role: 'user', text: userMsg }])
    setChatLoading(true)
    let code = fileContent.content
    if (editorRef.current) {
      const sel = editorRef.current.getSelection()
      if (sel && !sel.isEmpty()) code = editorRef.current.getModel().getValueInRange(sel)
    }
    try {
      const res = await fetch('/api/v1/ai/chat', { method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ code, instruction: userMsg, language: fileContent.language, file_path: fileContent.path }) })
      const data = await res.json()
      setChatMessages(prev => [...prev, { role: 'ai', text: data.response, code: data.code }])
    } catch (e) {
      setChatMessages(prev => [...prev, { role: 'ai', text: `Error: ${e.message}` }])
    } finally { setChatLoading(false) }
  }

  const applyCode = (code) => {
    if (!editorRef.current) return
    const editor = editorRef.current
    const sel = editor.getSelection()
    if (sel && !sel.isEmpty()) editor.executeEdits('ai-apply', [{ range: sel, text: code }])
    else {
      const pos = editor.getPosition()
      editor.executeEdits('ai-apply', [{ range: { startLineNumber: pos.lineNumber, startColumn: pos.column, endLineNumber: pos.lineNumber, endColumn: pos.column }, text: '\n' + code + '\n' }])
    }
    setModified(true)
  }

  const allRepos = (projects || []).flatMap(p => (p.repositories || []).map(r => ({ ...r, projectName: p.name })))

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <h2 className="text-xl font-bold text-white">File Browser</h2>
        <div className="flex gap-2">
          {fileContent && (
            <button onClick={() => setChatOpen(!chatOpen)}
              className={`px-3 py-1.5 text-xs font-medium rounded-lg border transition-colors ${chatOpen ? 'text-violet-400 bg-violet-500/10 border-violet-500/20' : 'text-gray-500 bg-white/[0.03] border-white/[0.06] hover:text-violet-400'}`}>
              🤖 AI Chat
            </button>
          )}
          {modified && <button onClick={saveFile} className="btn-glow text-xs">Save</button>}
        </div>
      </div>

      <select value={selectedRepo || ''} onChange={e => { setSelectedRepo(e.target.value); loadFiles(e.target.value, '/') }} className="input-dark max-w-md">
        <option value="">Select a repository...</option>
        {allRepos.map(r => <option key={r.id} value={r.id}>{r.projectName} / {r.name}</option>)}
      </select>

      {selectedRepo && (
        <div className="flex gap-3 h-[calc(100vh-220px)]">
          {/* Tree */}
          <div className="w-56 card p-3 overflow-y-auto flex-shrink-0">
            <div className="flex items-center gap-1 mb-3 text-xs text-gray-500">
              <button onClick={() => loadFiles(selectedRepo, '/')} className="hover:text-violet-400">/</button>
              {currentPath.split('/').filter(Boolean).map((part, i, arr) => (
                <span key={i}><span className="text-gray-700">/</span><button onClick={() => loadFiles(selectedRepo, '/' + arr.slice(0, i + 1).join('/'))} className="hover:text-violet-400">{part}</button></span>
              ))}
            </div>
            {currentPath !== '/' && <button onClick={() => loadFiles(selectedRepo, '/' + currentPath.split('/').filter(Boolean).slice(0, -1).join('/'))} className="w-full text-left px-2 py-1.5 text-sm text-gray-500 hover:text-gray-300 hover:bg-white/[0.03] rounded-lg">← ..</button>}
            {files.map(f => (
              <button key={f.path} onClick={() => navigate(f)} className={`w-full text-left px-2 py-1.5 text-sm rounded-lg transition-all flex items-center gap-2 ${fileContent?.path === f.path ? 'bg-violet-500/10 text-violet-400' : 'text-gray-400 hover:text-gray-200 hover:bg-white/[0.03]'}`}>
                <span className="text-xs">{f.is_dir ? '📁' : '📄'}</span><span className="truncate">{f.name}</span>
              </button>
            ))}
          </div>

          {/* Editor */}
          <div className="flex-1 card overflow-hidden flex flex-col min-w-0">
            {fileContent ? (<>
              <div className="px-4 py-2 border-b border-white/[0.04] flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <span className="text-xs text-gray-500">{fileContent.path}</span>
                  <span className="badge badge-info text-[10px]">{fileContent.language}</span>
                  {modified && <span className="badge badge-warning text-[10px]">Modified</span>}
                </div>
                <span className="text-[10px] text-gray-700">⌘Space: AI Complete | ⌘I: Chat | ⌘S: Save</span>
              </div>
              <Editor height="100%" language={fileContent.language} value={fileContent.content} theme="vs-dark"
                onChange={(v) => { setFileContent({...fileContent, content: v || ''}); setModified(true) }}
                options={{ fontSize: 13, fontFamily: "'JetBrains Mono', 'Fira Code', monospace", minimap: { enabled: true }, scrollBeyondLastLine: false, padding: { top: 16 }, smoothScrolling: true, cursorBlinking: 'smooth', cursorSmoothCaretAnimation: 'on', bracketPairColorization: { enabled: true }, tabSize: 2, automaticLayout: true }}
                onMount={(editor, monaco) => {
                  editorRef.current = editor
                  editor.addCommand(monaco.KeyMod.CtrlCmd | monaco.KeyCode.KeyS, saveFile)
                  editor.addCommand(monaco.KeyMod.CtrlCmd | monaco.KeyCode.Space, triggerAiComplete)
                  editor.addCommand(monaco.KeyMod.CtrlCmd | monaco.KeyCode.KeyI, () => setChatOpen(p => !p))
                }}
              />
            </>) : (
              <div className="flex-1 flex items-center justify-center text-gray-600 flex-col gap-3">
                <div className="text-5xl opacity-20">📄</div><p className="text-sm">Select a file to edit</p>
              </div>
            )}
          </div>

          {/* AI Chat Panel */}
          {chatOpen && fileContent && (
            <div className="w-80 card flex flex-col flex-shrink-0">
              <div className="px-4 py-3 border-b border-white/[0.04] flex items-center justify-between">
                <span className="text-sm font-medium text-white">🤖 AI Assistant</span>
                <button onClick={() => setChatOpen(false)} className="text-gray-600 hover:text-gray-400">✕</button>
              </div>
              <div className="flex-1 overflow-y-auto p-4 space-y-3">
                {chatMessages.length === 0 && (
                  <div className="text-center py-6 space-y-1">
                    <p className="text-xs text-gray-600 mb-3">Select code + ask, or ask about the whole file</p>
                    {['Explain this', 'Refactor', 'Add error handling', 'Write tests', 'Fix bugs'].map(s => (
                      <button key={s} onClick={() => setChatInput(s)} className="block w-full text-left px-3 py-1.5 text-xs text-gray-500 hover:text-violet-400 hover:bg-violet-500/5 rounded-lg">→ {s}</button>
                    ))}
                  </div>
                )}
                {chatMessages.map((msg, i) => (
                  <div key={i} className={msg.role === 'user' ? 'text-right' : ''}>
                    <div className={`inline-block max-w-full text-left px-3 py-2 rounded-xl text-xs ${msg.role === 'user' ? 'bg-violet-500/10 text-violet-300 border border-violet-500/15' : 'bg-white/[0.03] text-gray-300 border border-white/[0.06]'}`}>
                      <p className="whitespace-pre-wrap">{msg.text}</p>
                      {msg.code && <button onClick={() => applyCode(msg.code)} className="mt-2 text-[10px] text-violet-400 hover:text-violet-300 font-medium block">Apply code →</button>}
                    </div>
                  </div>
                ))}
                {chatLoading && <div className="flex items-center gap-2 text-xs text-gray-500"><div className="w-3 h-3 border border-violet-500/30 border-t-violet-500 rounded-full animate-spin"></div>Thinking...</div>}
              </div>
              <div className="p-3 border-t border-white/[0.04]">
                <div className="flex gap-2">
                  <input value={chatInput} onChange={e => setChatInput(e.target.value)} onKeyDown={e => e.key === 'Enter' && !e.shiftKey && sendChat()}
                    placeholder="Ask about the code..." className="flex-1 px-3 py-2 bg-white/[0.03] border border-white/[0.06] rounded-lg text-xs text-gray-300 placeholder-gray-600 focus:outline-none focus:ring-1 focus:ring-violet-500/25" />
                  <button onClick={sendChat} disabled={chatLoading} className="px-3 py-2 bg-violet-500/10 border border-violet-500/15 rounded-lg text-violet-400 text-xs hover:bg-violet-500/20 disabled:opacity-50">→</button>
                </div>
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  )
}
