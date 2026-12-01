import { useState } from 'react'
import { Upload, Github, Play, Loader2 } from 'lucide-react'
import { uploadRepositoryZip, ingestGithubRepo, loadDemoRepository } from '../services/api'

export default function FileUpload({ onRepositoryLoaded }) {
  const [tab, setTab] = useState('demo')
  const [repoUrl, setRepoUrl] = useState('')
  const [branch, setBranch] = useState('')
  const [token, setToken] = useState('')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  const handleZip = async (e) => {
    const file = e.target.files?.[0]
    if (!file) return
    setLoading(true)
    setError('')
    try {
      const { data } = await uploadRepositoryZip(file)
      onRepositoryLoaded(data)
    } catch (err) {
      setError(err.response?.data?.detail || 'Failed to upload ZIP archive.')
    } finally {
      setLoading(false)
    }
  }

  const handleGithub = async (e) => {
    e.preventDefault()
    if (!repoUrl.trim()) return
    setLoading(true)
    setError('')
    try {
      const { data } = await ingestGithubRepo({
        repo_url: repoUrl.trim(),
        branch: branch.trim() || null,
        token: token.trim() || null,
      })
      onRepositoryLoaded(data)
    } catch (err) {
      setError(err.response?.data?.detail || 'Failed to clone GitHub repository.')
    } finally {
      setLoading(false)
    }
  }

  const handleDemo = async () => {
    setLoading(true)
    setError('')
    try {
      const { data } = await loadDemoRepository()
      onRepositoryLoaded(data)
    } catch (err) {
      setError(err.response?.data?.detail || 'Failed to load demo project.')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="bg-surface-900 border border-surface-700 rounded-xl p-5 space-y-4">
      <div className="flex gap-2 border-b border-surface-700 pb-3">
        {[
          { id: 'demo', label: 'Demo Project', icon: Play },
          { id: 'zip', label: 'ZIP Upload', icon: Upload },
          { id: 'github', label: 'GitHub Repo', icon: Github },
        ].map(({ id, label, icon: Icon }) => (
          <button
            key={id}
            type="button"
            onClick={() => setTab(id)}
            className={`flex items-center gap-2 px-3 py-1.5 rounded-lg text-xs font-medium transition ${
              tab === id
                ? 'bg-sage-500/15 text-sage-400 border border-sage-500/30'
                : 'text-ivory-400 hover:text-ivory-200 bg-surface-800'
            }`}
          >
            <Icon className="w-3.5 h-3.5" />
            {label}
          </button>
        ))}
      </div>

      {tab === 'demo' && (
        <div className="space-y-3">
          <p className="text-sm text-ivory-300">
            Load the built-in <code className="text-sage-400">payflow-demo-app</code> (PayFlow SDK v1.0 → v2.0) with
            real Pytest tests and an intentional migration failure to demonstrate the self-correction loop.
          </p>
          <button
            type="button"
            disabled={loading}
            onClick={handleDemo}
            className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-terracotta-600 hover:bg-terracotta-500 text-ivory-100 text-sm font-medium disabled:opacity-50"
          >
            {loading ? <Loader2 className="w-4 h-4 animate-spin" /> : <Play className="w-4 h-4" />}
            Load Demo Repository
          </button>
        </div>
      )}

      {tab === 'zip' && (
        <label className="flex flex-col items-center justify-center border-2 border-dashed border-surface-700 rounded-xl p-8 cursor-pointer hover:border-terracotta-500/50 transition">
          <Upload className="w-8 h-8 text-ivory-400 mb-2" />
          <span className="text-sm text-ivory-300 font-medium">
            {loading ? 'Uploading and validating ZIP...' : 'Click to select a Python project .zip archive'}
          </span>
          <span className="text-xs text-ivory-500 mt-1">
            Path traversal protected • Ignores .git, venv, __pycache__, node_modules
          </span>
          <input type="file" accept=".zip" onChange={handleZip} className="hidden" disabled={loading} />
        </label>
      )}

      {tab === 'github' && (
        <form onSubmit={handleGithub} className="space-y-3">
          <div>
            <label className="block text-xs text-ivory-400 mb-1">GitHub Repository URL</label>
            <input
              type="url"
              required
              placeholder="https://github.com/owner/repo"
              value={repoUrl}
              onChange={(e) => setRepoUrl(e.target.value)}
              className="w-full px-3 py-2 rounded-lg bg-surface-800 border border-surface-700 text-sm text-ivory-100 focus:outline-none focus:border-terracotta-500"
            />
          </div>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
            <div>
              <label className="block text-xs text-ivory-400 mb-1">Branch (optional)</label>
              <input
                type="text"
                placeholder="main"
                value={branch}
                onChange={(e) => setBranch(e.target.value)}
                className="w-full px-3 py-2 rounded-lg bg-surface-800 border border-surface-700 text-sm text-ivory-100"
              />
            </div>
            <div>
              <label className="block text-xs text-ivory-400 mb-1">Access Token (optional, private repos)</label>
              <input
                type="password"
                placeholder="ghp_..."
                value={token}
                onChange={(e) => setToken(e.target.value)}
                className="w-full px-3 py-2 rounded-lg bg-surface-800 border border-surface-700 text-sm text-ivory-100"
              />
            </div>
          </div>
          <button
            type="submit"
            disabled={loading}
            className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-terracotta-600 hover:bg-terracotta-500 text-ivory-100 text-sm font-medium disabled:opacity-50"
          >
            {loading ? <Loader2 className="w-4 h-4 animate-spin" /> : <Github className="w-4 h-4" />}
            Clone Repository
          </button>
        </form>
      )}

      {error && (
        <div className="p-3 rounded-lg bg-coral-500/10 border border-coral-500/30 text-xs text-coral-300">
          {error}
        </div>
      )}
    </div>
  )
}
