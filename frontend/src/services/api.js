import axios from 'axios'

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000'

const api = axios.create({
  baseURL: API_BASE_URL,
  timeout: 60000,
})

export const getWsBaseUrl = () => {
  return API_BASE_URL.replace(/^http/, 'ws')
}

export const healthCheck = () => api.get('/health')
export const getDashboardStats = () => api.get('/api/dashboard/stats')

export const uploadRepositoryZip = (file) => {
  const formData = new FormData()
  formData.append('file', file)
  return api.post('/api/upload', formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
  })
}

export const loadDemoRepository = () => api.post('/api/repository/demo')
export const ingestGithubRepo = (payload) => api.post('/api/repository/github', payload)
export const listRepositories = () => api.get('/api/repositories')
export const getRepositoryDetails = (id) => api.get(`/api/repository/${id}`)
export const readRepositoryFile = (id, path) =>
  api.get(`/api/repository/${id}/file`, { params: { path } })

export const analyseChangelog = (payload) => api.post('/api/changelog/analyse', payload)
export const uploadChangelogFile = (file, library, provider) => {
  const formData = new FormData()
  formData.append('file', file)
  if (library) formData.append('library', library)
  if (provider) formData.append('provider', provider)
  return api.post('/api/changelog/upload', formData)
}

export const scanRepository = (payload) => api.post('/api/analysis/scan', payload)
export const generateMigrationPlan = (payload) => api.post('/api/migration/plan', payload)
export const startMigration = (payload) => api.post('/api/migration/start', payload)
export const getMigrationStatus = (id) => api.get(`/api/migration/${id}/status`)
export const getMigrationDiff = (id) => api.get(`/api/migration/${id}/diff`)
export const approveMigrationPatches = (id, payload) =>
  api.post(`/api/migration/${id}/approve`, payload)
export const rollbackMigration = (id) => api.post(`/api/migration/${id}/rollback`)
export const listMigrations = (search = '') =>
  api.get('/api/migrations', { params: { search } })

export const runTests = (payload) => api.post('/api/testing/run', payload)

export const listReports = () => api.get('/api/reports')
export const getReport = (id) => api.get(`/api/reports/${id}`)
export const getReportDownloadUrl = (id, format = 'md') =>
  `${API_BASE_URL}/api/reports/${id}/download?format=${format}`

export const getProviders = () => api.get('/api/settings/providers')
export const testProvider = (payload) => api.post('/api/settings/test-provider', payload)
export const updateSettings = (payload) => api.post('/api/settings/update', payload)

export const getLLMHealth = () => api.get('/api/llm/health')
export const analyzeWithLLM = (payload) => api.post('/api/llm/analyze', payload)
export const explainFailureWithLLM = (payload) => api.post('/api/llm/explain-failure', payload)

export const chatWithAssistant = (payload) => api.post('/api/assistant/chat', payload)
export const applyAssistantFix = (payload) => api.post('/api/assistant/apply-fix', payload)

export default api
