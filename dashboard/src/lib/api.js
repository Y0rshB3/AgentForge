const BASE = '/api/v1'

async function request(path, options = {}) {
  const token = localStorage.getItem('token')
  const headers = { 'Content-Type': 'application/json', ...options.headers }
  if (token) headers['Authorization'] = `Bearer ${token}`
  const res = await fetch(`${BASE}${path}`, { headers, ...options })
  if (!res.ok) throw new Error(`API error: ${res.status}`)
  return res.json()
}

const post = (path, data) => request(path, { method: 'POST', body: JSON.stringify(data) })
const put = (path, data) => request(path, { method: 'PUT', body: JSON.stringify(data) })
const del = (path) => request(path, { method: 'DELETE' })

export const api = {
  // Projects
  getProjects: () => request('/projects/'),
  createProject: (data) => post('/projects/', data),
  deleteProject: (id) => del(`/projects/${id}`),

  // Repositories
  getRepos: (projectId) => request(`/repositories/by-project/${projectId}`),
  createRepo: (data) => post('/repositories/', data),
  scanRepo: (id, inc = false) => post(`/repositories/${id}/scan?incremental=${inc}`),

  // Files
  getFiles: (repoId, path = '/') => request(`/repositories/${repoId}/files?path=${path}`),
  getFileContent: (repoId, path) => request(`/repositories/${repoId}/files/content?path=${path}`),
  saveFileContent: (repoId, path, content) => put(`/repositories/${repoId}/files/content?path=${path}`, { content }),

  // Tasks
  getTasks: (params = {}) => request(`/tasks/?${new URLSearchParams(params)}`),
  createTask: (data) => post('/tasks/', data),

  // Agents
  getAgents: () => request('/agents/'),
  updateAgentModel: (type, data) => put(`/agents/${type}/model`, data),
  createAgent: (data) => post('/plugins/agents/' + data.name, data),
  deleteAgent: (name) => del(`/plugins/agents/${name}`),
  getPluginAgents: () => request('/plugins/agents'),

  // Notes
  getNotes: (projectId) => request(`/notes/${projectId ? '?project_id=' + projectId : ''}`),
  createNote: (data) => post('/notes/', data),
  updateNote: (id, data) => put(`/notes/${id}`, data),
  deleteNote: (id) => del(`/notes/${id}`),

  // Todos
  getTodos: (projectId) => request(`/todos/${projectId ? '?project_id=' + projectId : ''}`),
  createTodo: (data) => post('/todos/', data),
  updateTodo: (id, data) => put(`/todos/${id}`, data),
  deleteTodo: (id) => del(`/todos/${id}`),

  // Teams
  getTeams: () => request('/teams/'),
  createTeam: (data) => post('/teams/', data),
  addTeamMember: (teamId, data) => post(`/teams/${teamId}/members`, data),

  // Admin
  getModels: () => request('/admin/models'),
  createModel: (data) => post('/admin/models', data),
  toggleModel: (id) => put(`/admin/models/${id}/toggle`),
  deleteModel: (id) => del(`/admin/models/${id}`),
  getUsers: () => request('/admin/users'),
  toggleBan: (id) => put(`/admin/users/${id}/ban`),
  getTickets: () => request('/admin/support'),

  // User API Keys
  getMyKeys: () => request('/user/api-keys/'),
  addKey: (data) => post('/user/api-keys/', data),
  deleteKey: (id) => del(`/user/api-keys/${id}`),
  testKey: (id) => post(`/user/api-keys/${id}/test`),

  // Metrics
  getOverviewMetrics: () => request('/metrics/overview'),

  // Health
  health: () => request('/health'),
  healthChecks: () => request('/health/checks'),
}
