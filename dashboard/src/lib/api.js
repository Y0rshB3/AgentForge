const BASE = '/api/v1'

async function request(path, options = {}) {
  const res = await fetch(`${BASE}${path}`, {
    headers: { 'Content-Type': 'application/json', ...options.headers },
    ...options,
  })
  if (!res.ok) throw new Error(`API error: ${res.status}`)
  return res.json()
}

export const api = {
  // Projects
  getProjects: () => request('/projects/'),
  createProject: (data) => request('/projects/', { method: 'POST', body: JSON.stringify(data) }),
  scanProject: (id, incremental = false) =>
    request(`/projects/${id}/scan?incremental=${incremental}`, { method: 'POST' }),

  // Tasks
  getTasks: (params = {}) => {
    const qs = new URLSearchParams(params).toString()
    return request(`/tasks/${qs ? '?' + qs : ''}`)
  },
  getTask: (id) => request(`/tasks/${id}`),
  createTask: (data) => request('/tasks/', { method: 'POST', body: JSON.stringify(data) }),

  // Agents
  getAgents: () => request('/agents/'),
  updateAgentModel: (agentType, data) =>
    request(`/agents/${agentType}/model`, { method: 'PUT', body: JSON.stringify(data) }),

  // Metrics
  getOverviewMetrics: () => request('/metrics/overview'),
  getProjectMetrics: (id) => request(`/metrics/by-project/${id}`),

  // Executions
  getExecutions: (taskId) => request(`/executions/by-task/${taskId}`),

  // Health
  health: () => request('/health'),
}
