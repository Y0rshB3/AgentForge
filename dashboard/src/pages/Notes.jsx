import { useState } from 'react'
import { api } from '../lib/api'
import { useApi } from '../hooks/useApi'

export default function Notes() {
  const { data: notes, loading, refetch } = useApi(api.getNotes)
  const [editing, setEditing] = useState(null)
  const [title, setTitle] = useState('')
  const [content, setContent] = useState('')

  const handleCreate = async () => {
    if (!title.trim()) return
    await api.createNote({ title, content })
    setTitle(''); setContent(''); refetch()
  }

  const handleSave = async (id) => {
    await api.updateNote(id, { title: editing.title, content: editing.content })
    setEditing(null); refetch()
  }

  if (loading) return <div className="flex items-center justify-center h-64"><div className="w-6 h-6 border-2 border-violet-500/30 border-t-violet-500 rounded-full animate-spin"></div></div>

  return (
    <div className="space-y-6">
      <h2 className="text-xl font-bold text-white">Notes</h2>

      {/* Create */}
      <div className="card p-5 space-y-3">
        <input value={title} onChange={e => setTitle(e.target.value)} placeholder="Note title..." className="input-dark" />
        <textarea value={content} onChange={e => setContent(e.target.value)} placeholder="Write in markdown..." rows={4} className="input-dark resize-none" />
        <button onClick={handleCreate} className="btn-glow">Add Note</button>
      </div>

      {/* List */}
      <div className="grid grid-cols-2 gap-4">
        {(notes || []).map(n => (
          <div key={n.id} className="card-glow p-5">
            {editing?.id === n.id ? (
              <div className="space-y-3">
                <input value={editing.title} onChange={e => setEditing({...editing, title: e.target.value})} className="input-dark" />
                <textarea value={editing.content} onChange={e => setEditing({...editing, content: e.target.value})} rows={4} className="input-dark resize-none" />
                <div className="flex gap-2">
                  <button onClick={() => handleSave(n.id)} className="btn-glow text-xs">Save</button>
                  <button onClick={() => setEditing(null)} className="text-xs text-gray-500">Cancel</button>
                </div>
              </div>
            ) : (
              <>
                <div className="flex items-start justify-between">
                  <h3 className="font-semibold text-white">{n.title}</h3>
                  <div className="flex gap-2">
                    {n.pinned && <span className="text-xs text-amber-400">📌</span>}
                    <button onClick={() => setEditing({id: n.id, title: n.title, content: n.content})} className="text-xs text-violet-400">Edit</button>
                    <button onClick={async () => { await api.deleteNote(n.id); refetch() }} className="text-xs text-red-400">Delete</button>
                  </div>
                </div>
                <p className="text-sm text-gray-400 mt-2 whitespace-pre-wrap line-clamp-4">{n.content || 'Empty note'}</p>
              </>
            )}
          </div>
        ))}
      </div>
    </div>
  )
}
