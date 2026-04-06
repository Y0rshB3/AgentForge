import { useState } from 'react'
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

  const loadFiles = async (repoId, path) => {
    const data = await api.getFiles(repoId, path)
    setFiles(data)
    setCurrentPath(path)
    setFileContent(null)
  }

  const openFile = async (repoId, path) => {
    const data = await api.getFileContent(repoId, path)
    setFileContent(data)
    setModified(false)
  }

  const saveFile = async () => {
    if (!selectedRepo || !fileContent) return
    await api.saveFileContent(selectedRepo, fileContent.path, fileContent.content)
    setModified(false)
  }

  const navigate = (entry) => {
    if (entry.is_dir) {
      loadFiles(selectedRepo, entry.path)
    } else {
      openFile(selectedRepo, entry.path)
    }
  }

  // Repo selector from projects
  const allRepos = (projects || []).flatMap(p => (p.repositories || []).map(r => ({ ...r, projectName: p.name })))

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <h2 className="text-xl font-bold text-white">File Browser</h2>
        {modified && (
          <button onClick={saveFile} className="btn-glow text-xs">Save Changes</button>
        )}
      </div>

      {/* Repo selector */}
      <select value={selectedRepo || ''} onChange={e => { setSelectedRepo(e.target.value); loadFiles(e.target.value, '/') }}
        className="input-dark max-w-md">
        <option value="">Select a repository...</option>
        {allRepos.map(r => (
          <option key={r.id} value={r.id}>{r.projectName} / {r.name}</option>
        ))}
      </select>

      {selectedRepo && (
        <div className="flex gap-4 h-[calc(100vh-220px)]">
          {/* File tree */}
          <div className="w-64 card p-3 overflow-y-auto flex-shrink-0">
            {/* Breadcrumb */}
            <div className="flex items-center gap-1 mb-3 text-xs text-gray-500">
              <button onClick={() => loadFiles(selectedRepo, '/')} className="hover:text-violet-400">/</button>
              {currentPath.split('/').filter(Boolean).map((part, i, arr) => (
                <span key={i}>
                  <span className="text-gray-700">/</span>
                  <button onClick={() => loadFiles(selectedRepo, '/' + arr.slice(0, i + 1).join('/'))}
                    className="hover:text-violet-400">{part}</button>
                </span>
              ))}
            </div>

            {currentPath !== '/' && (
              <button onClick={() => loadFiles(selectedRepo, '/' + currentPath.split('/').filter(Boolean).slice(0, -1).join('/'))}
                className="w-full text-left px-2 py-1.5 text-sm text-gray-500 hover:text-gray-300 hover:bg-white/[0.03] rounded-lg">
                ← ..
              </button>
            )}

            {files.map(f => (
              <button key={f.path} onClick={() => navigate(f)}
                className={`w-full text-left px-2 py-1.5 text-sm rounded-lg transition-all flex items-center gap-2 ${
                  fileContent?.path === f.path ? 'bg-violet-500/10 text-violet-400' : 'text-gray-400 hover:text-gray-200 hover:bg-white/[0.03]'
                }`}>
                <span className="text-xs">{f.is_dir ? '📁' : '📄'}</span>
                <span className="truncate">{f.name}</span>
              </button>
            ))}
          </div>

          {/* Monaco Editor */}
          <div className="flex-1 card overflow-hidden flex flex-col">
            {fileContent ? (
              <>
                <div className="px-4 py-2 border-b border-white/[0.04] flex items-center justify-between">
                  <div className="flex items-center gap-2">
                    <span className="text-xs text-gray-500">{fileContent.path}</span>
                    <span className="badge badge-info text-[10px]">{fileContent.language}</span>
                    {modified && <span className="badge badge-warning text-[10px]">Modified</span>}
                  </div>
                  <div className="flex items-center gap-2">
                    {modified && (
                      <button onClick={saveFile} className="px-3 py-1 text-xs font-medium text-violet-400 bg-violet-500/10 border border-violet-500/15 rounded-lg hover:bg-violet-500/20 transition-colors">
                        ⌘S Save
                      </button>
                    )}
                  </div>
                </div>
                <Editor
                  height="100%"
                  language={fileContent.language}
                  value={fileContent.content}
                  theme="vs-dark"
                  onChange={(value) => { setFileContent({...fileContent, content: value || ''}); setModified(true) }}
                  options={{
                    fontSize: 13,
                    fontFamily: "'JetBrains Mono', 'Fira Code', monospace",
                    minimap: { enabled: true, scale: 1 },
                    scrollBeyondLastLine: false,
                    padding: { top: 16 },
                    smoothScrolling: true,
                    cursorBlinking: 'smooth',
                    cursorSmoothCaretAnimation: 'on',
                    renderLineHighlight: 'all',
                    bracketPairColorization: { enabled: true },
                    wordWrap: 'on',
                    tabSize: 2,
                    automaticLayout: true,
                  }}
                  onMount={(editor) => {
                    // Ctrl+S / Cmd+S para guardar
                    editor.addCommand(2048 | 49 /* KeyMod.CtrlCmd | KeyCode.KeyS */, () => {
                      saveFile()
                    })
                  }}
                />
              </>
            ) : (
              <div className="flex-1 flex items-center justify-center text-gray-600 flex-col gap-3">
                <div className="text-5xl opacity-20">📄</div>
                <p className="text-sm">Select a file to view/edit</p>
                <p className="text-xs text-gray-700">Full VS Code-like editor with syntax highlighting</p>
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  )
}
