const BASE = '/api/v1'

async function request(path, options = {}) {
  const token = localStorage.getItem('token')
  const headers = { 'Content-Type': 'application/json', ...options.headers }
  if (token) headers['Authorization'] = `Bearer ${token}`
  const res = await fetch(`${BASE}${path}`, { headers, ...options })
  if (!res.ok) {
    const body = await res.json().catch(() => ({}))
    throw new Error(body.detail || `API error: ${res.status}`)
  }
  return res.json()
}

const post = (path, data) => request(path, { method: 'POST', body: JSON.stringify(data) })
const put = (path, data) => request(path, { method: 'PUT', body: JSON.stringify(data) })
const del = (path) => request(path, { method: 'DELETE' })

export const api = {
  // Projects
  getProjects: () => request('/projects/'),
  getProject: (id) => request(`/projects/${id}`),
  createProject: (data) => post('/projects/', data),
  updateProject: (id, data) => put(`/projects/${id}`, data),
  deleteProject: (id) => del(`/projects/${id}`),

  // Repositories
  getRepos: (projectId) => request(`/repositories/by-project/${projectId}`),
  createRepo: (data) => post('/repositories/', data),
  deleteRepo: (id) => del(`/repositories/${id}`),
  scanRepo: (id, inc = false) => post(`/repositories/${id}/scan?incremental=${inc}`),

  // Files
  getFiles: (repoId, path = '/') => request(`/repositories/${repoId}/files?path=${path}`),
  getFileContent: (repoId, path) => request(`/repositories/${repoId}/files/content?path=${path}`),
  saveFileContent: (repoId, path, content) => put(`/repositories/${repoId}/files/content?path=${path}`, { content }),

  // Tasks
  getTasks: (params = {}) => request(`/tasks/?${new URLSearchParams(params)}`),
  getTask: (id) => request(`/tasks/${id}`),
  createTask: (data) => post('/tasks/', data),
  startTask: (id, mode = 'terminal') => post(`/tasks/${id}/start`, { mode }),
  respondToTask: (id, message) => post(`/tasks/${id}/respond`, { message }),
  reviewTask: (id, action, feedback = '') => post(`/tasks/${id}/review`, { action, feedback }),

  // Task Chat
  getTaskChat: (taskId) => request(`/tasks/${taskId}/chat/`),
  sendTaskChat: (taskId, message) => post(`/tasks/${taskId}/chat/`, { message }),

  // Executions
  getExecutions: (taskId) => request(`/executions/by-task/${taskId}`),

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
  removeTeamMember: (teamId, userId) => del(`/teams/${teamId}/members/${userId}`),

  // Project Teams (compartir)
  getProjectTeams: (projectId) => request(`/projects/${projectId}/teams`),
  shareProjectWithTeam: (projectId, teamId) => post(`/projects/${projectId}/teams`, { team_id: teamId }),
  unshareProjectTeam: (projectId, teamId) => del(`/projects/${projectId}/teams/${teamId}`),

  // Project Agents (equipo de agentes del proyecto)
  getProjectAgents: (projectId) => request(`/projects/${projectId}/agents/`),
  getAvailableAgents: (projectId) => request(`/projects/${projectId}/agents/available`),
  addProjectAgent: (projectId, data) => post(`/projects/${projectId}/agents/`, data),
  updateProjectAgent: (projectId, agentId, data) => put(`/projects/${projectId}/agents/${agentId}`, data),
  removeProjectAgent: (projectId, agentId) => del(`/projects/${projectId}/agents/${agentId}`),

  // Agent Definitions (custom agents)
  getAgentDefs: () => request('/agent-definitions/'),
  createAgentDef: (data) => post('/agent-definitions/', data),
  createAgentFromYaml: (yaml) => post('/agent-definitions/from-yaml', { yaml_content: yaml }),
  createAgentFromAi: (description) => post('/agent-definitions/from-ai', { description }),
  createAgentFromDocument: (content) => post('/agent-definitions/from-document', { content }),
  updateAgentDef: (id, data) => put(`/agent-definitions/${id}`, data),
  deleteAgentDef: (id) => del(`/agent-definitions/${id}`),
  toggleAgentGlobal: (id) => put(`/agent-definitions/${id}/toggle-global`),

  // Project Agent AI
  autoGenerateTeam: (projectId, taskDesc) => post(`/projects/${projectId}/agents/auto-generate`, { task_description: taskDesc }),
  toggleProjectAgentGlobal: (projectId, agentId) => put(`/projects/${projectId}/agents/${agentId}/toggle-global`),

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

  // Notifications
  getNotifications: (unreadOnly = false) => request(`/notifications/?unread_only=${unreadOnly}`),
  getUnreadCount: () => request('/notifications/unread-count'),
  markRead: (id) => put(`/notifications/${id}/read`),
  markAllRead: () => put('/notifications/read-all'),

  // Search
  search: (q) => request(`/search?q=${encodeURIComponent(q)}`),

  // CLI & Workers
  getCliInfo: () => request('/cli/info'),
  getRunners: () => request('/cli/runners'),
  getWorkers: () => request('/workers'),
  disconnectWorker: (id) => del(`/workers/${id}`),

  // Profile
  getProfile: () => request('/auth/me'),
  updateProfile: (data) => put('/auth/me', data),
  changePassword: (data) => post('/auth/me/password', data),

  // Health
  health: () => request('/health'),
  healthChecks: () => request('/health/checks'),
}
