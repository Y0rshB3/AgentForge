import { useState, useEffect } from 'react'
import { api } from '../lib/api'

export default function CliSetup() {
  const [info, setInfo] = useState(null)
  const [workers, setWorkers] = useState([])
  const [copied, setCopied] = useState(null)

  const loadData = () => {
    api.getCliInfo().then(setInfo).catch(() => {})
    api.getWorkers().then(setWorkers).catch(() => setWorkers([]))
  }

  useEffect(() => {
    loadData()
    const interval = setInterval(loadData, 5000)
    return () => clearInterval(interval)
  }, [])

  const handleDisconnect = async (id) => {
    await api.disconnectWorker(id)
    loadData()
  }

  const copy = (text, id) => {
    navigator.clipboard.writeText(text)
    setCopied(id)
    setTimeout(() => setCopied(null), 2000)
  }

  const apiUrl = info?.api_url || 'http://localhost:9000'
  const installCmd = `curl -sL ${apiUrl}/api/v1/cli/install-script | bash`
  const uninstallCmd = `curl -sL ${apiUrl}/api/v1/cli/uninstall-script | bash`

  return (
    <div className="space-y-6 max-w-3xl">
      <div>
        <h2 className="text-xl font-bold text-white">Connect Local Worker</h2>
        <p className="text-sm text-gray-500 mt-1">Install the AgentForge CLI to connect your machine as a worker node</p>
      </div>

      {/* Workers Status */}
      <div className="card-glow p-5 space-y-4">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className={`w-3 h-3 rounded-full ${workers.length > 0 ? 'bg-emerald-500 animate-pulse' : 'bg-gray-600'}`}></div>
            <div>
              <p className="text-sm text-white font-medium">
                {workers.length > 0 ? `${workers.length} worker${workers.length > 1 ? 's' : ''} connected` : 'No workers connected'}
              </p>
              <p className="text-xs text-gray-600 mt-0.5">Workers execute tasks using your local repos and SSH keys</p>
            </div>
          </div>
          <span className="text-[10px] text-gray-700">Auto-refresh 5s</span>
        </div>

        {workers.length > 0 && (
          <div className="space-y-2 pt-2 border-t border-white/[0.04]">
            {workers.map(w => (
              <div key={w.id} className="flex items-center justify-between py-2 px-3 bg-white/[0.02] rounded-xl">
                <div className="flex items-center gap-3">
                  <div className={`w-2 h-2 rounded-full ${w.status === 'busy' ? 'bg-amber-500 animate-pulse' : 'bg-emerald-500'}`}></div>
                  <div>
                    <p className="text-xs text-white font-medium font-mono">{w.id}</p>
                    <p className="text-[10px] text-gray-600">{w.hostname || 'local'} | {w.uptime} | {w.tasks_completed} tasks done</p>
                  </div>
                </div>
                <div className="flex items-center gap-2">
                  <span className={`badge text-[9px] ${w.status === 'busy' ? 'badge-warning' : 'badge-success'}`}>{w.status}</span>
                  <button onClick={() => handleDisconnect(w.id)} className="text-[10px] text-red-400/60 hover:text-red-400">Disconnect</button>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Step 1: Install */}
      <div className="card p-6 space-y-4">
        <div className="flex items-center gap-3">
          <span className="w-7 h-7 rounded-lg bg-violet-500/10 flex items-center justify-center text-sm font-bold text-violet-400">1</span>
          <h3 className="font-semibold text-white">Install the CLI</h3>
        </div>
        <p className="text-xs text-gray-500 ml-10">Run this command in your terminal to download and install:</p>
        <div className="ml-10 relative group">
          <pre className="bg-[#0d0d14] border border-white/[0.08] rounded-xl px-4 py-3 text-xs text-cyan-400 font-mono overflow-x-auto">
            {installCmd}
          </pre>
          <button onClick={() => copy(installCmd, 'install')}
            className="absolute top-2 right-2 px-2 py-1 text-[10px] rounded-md bg-white/5 text-gray-500 hover:text-white opacity-0 group-hover:opacity-100 transition-opacity">
            {copied === 'install' ? '✓ Copied' : 'Copy'}
          </button>
        </div>
        <p className="text-[10px] text-gray-700 ml-10">Or download manually: <a href="/api/v1/cli/download" className="text-violet-400 hover:text-violet-300">agentforge_cli.py</a></p>
      </div>

      {/* Step 2: Login */}
      <div className="card p-6 space-y-4">
        <div className="flex items-center gap-3">
          <span className="w-7 h-7 rounded-lg bg-violet-500/10 flex items-center justify-center text-sm font-bold text-violet-400">2</span>
          <h3 className="font-semibold text-white">Login</h3>
        </div>
        <p className="text-xs text-gray-500 ml-10">Authenticate with your AgentForge account:</p>
        <div className="ml-10 space-y-2">
          <div className="relative group">
            <pre className="bg-[#0d0d14] border border-white/[0.08] rounded-xl px-4 py-3 text-xs text-cyan-400 font-mono">
              agentforge login --email you@example.com --password yourpass
            </pre>
            <button onClick={() => copy('agentforge login --email you@example.com --password yourpass', 'login')}
              className="absolute top-2 right-2 px-2 py-1 text-[10px] rounded-md bg-white/5 text-gray-500 hover:text-white opacity-0 group-hover:opacity-100 transition-opacity">
              {copied === 'login' ? '✓ Copied' : 'Copy'}
            </button>
          </div>
          <p className="text-[10px] text-gray-700">Or use OAuth: <code className="text-gray-500">agentforge login</code> (opens browser)</p>
        </div>
      </div>

      {/* Step 3: Attach repo */}
      <div className="card p-6 space-y-4">
        <div className="flex items-center gap-3">
          <span className="w-7 h-7 rounded-lg bg-violet-500/10 flex items-center justify-center text-sm font-bold text-violet-400">3</span>
          <h3 className="font-semibold text-white">Attach your repos</h3>
        </div>
        <p className="text-xs text-gray-500 ml-10">Link a local git repository to a project:</p>
        <div className="ml-10 relative group">
          <pre className="bg-[#0d0d14] border border-white/[0.08] rounded-xl px-4 py-3 text-xs text-cyan-400 font-mono">
            agentforge attach ~/projects/my-app
          </pre>
          <button onClick={() => copy('agentforge attach ~/projects/my-app', 'attach')}
            className="absolute top-2 right-2 px-2 py-1 text-[10px] rounded-md bg-white/5 text-gray-500 hover:text-white opacity-0 group-hover:opacity-100 transition-opacity">
            {copied === 'attach' ? '✓ Copied' : 'Copy'}
          </button>
        </div>
        <p className="text-[10px] text-gray-700 ml-10">This registers your local repo with its path, branch, and remote URL.</p>
      </div>

      {/* Step 4: Connect */}
      <div className="card p-6 space-y-4">
        <div className="flex items-center gap-3">
          <span className="w-7 h-7 rounded-lg bg-violet-500/10 flex items-center justify-center text-sm font-bold text-violet-400">4</span>
          <h3 className="font-semibold text-white">Connect as worker</h3>
        </div>
        <p className="text-xs text-gray-500 ml-10">Start listening for tasks from the server:</p>
        <div className="ml-10 relative group">
          <pre className="bg-[#0d0d14] border border-white/[0.08] rounded-xl px-4 py-3 text-xs text-emerald-400 font-mono">
            agentforge connect
          </pre>
          <button onClick={() => copy('agentforge connect', 'connect')}
            className="absolute top-2 right-2 px-2 py-1 text-[10px] rounded-md bg-white/5 text-gray-500 hover:text-white opacity-0 group-hover:opacity-100 transition-opacity">
            {copied === 'connect' ? '✓ Copied' : 'Copy'}
          </button>
        </div>
        <p className="text-[10px] text-gray-700 ml-10">Your machine is now a worker node. Tasks created in the dashboard will be executed locally.</p>
      </div>

      {/* All Commands */}
      <div className="card p-6 space-y-4">
        <h3 className="font-semibold text-white text-sm">All Commands</h3>
        <div className="grid gap-2">
          {(info?.commands || [
            { name: 'login', description: 'Authenticate (OAuth or email/password)' },
            { name: 'connect', description: 'Connect as local worker' },
            { name: 'attach', description: 'Register a local repo to a project' },
            { name: 'scan', description: 'Scan a local repo for RAG indexing' },
            { name: 'status', description: 'Show connection status' },
            { name: 'projects', description: 'List projects and repos' },
            { name: 'exec', description: 'Run a command in a repo directory' },
            { name: 'help', description: 'Show help and examples' },
            { name: 'uninstall', description: 'Remove CLI from your machine' },
          ]).map(cmd => (
            <div key={cmd.name} className="flex items-center gap-4 py-1.5">
              <code className="text-xs text-violet-400 font-mono w-24">agentforge {cmd.name}</code>
              <span className="text-xs text-gray-500">{cmd.description}</span>
            </div>
          ))}
        </div>
      </div>

      {/* Uninstall */}
      <div className="card p-5 border-red-500/10">
        <div className="flex items-center justify-between">
          <div>
            <h3 className="text-sm font-medium text-gray-400">Uninstall CLI</h3>
            <p className="text-[10px] text-gray-600 mt-0.5">Remove AgentForge CLI from your machine</p>
          </div>
          <div className="relative group">
            <code className="text-[10px] text-gray-600 font-mono cursor-pointer hover:text-red-400 transition-colors"
              onClick={() => copy('agentforge uninstall', 'uninstall')}>
              agentforge uninstall {copied === 'uninstall' ? '✓' : ''}
            </code>
          </div>
        </div>
      </div>
    </div>
  )
}
