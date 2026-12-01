import { useEffect, useState } from 'react'
import { CheckCircle2, XCircle, Save, FlaskConical } from 'lucide-react'
import Header from '../components/Header'
import { getProviders, testProvider, updateSettings } from '../services/api'

export default function Settings() {
  const [config, setConfig] = useState(null)
  const [defaultProvider, setDefaultProvider] = useState('ollama')
  const [geminiModel, setGeminiModel] = useState('gemini-2.0-flash')
  const [groqModel, setGroqModel] = useState('llama-3.3-70b-versatile')
  const [ollamaModel, setOllamaModel] = useState('qwen2.5-coder:1.5b')
  const [ollamaUrl, setOllamaUrl] = useState('http://localhost:11434')
  const [geminiKey, setGeminiKey] = useState('')
  const [groqKey, setGroqKey] = useState('')
  const [maxRetries, setMaxRetries] = useState(3)
  const [testResults, setTestResults] = useState({})
  const [savedMsg, setSavedMsg] = useState('')

  useEffect(() => {
    getProviders().then((res) => {
      setConfig(res.data)
      setDefaultProvider(res.data.default_provider || 'deterministic')
      setMaxRetries(res.data.max_migration_retries || 3)
      for (const p of res.data.providers || []) {
        if (p.id === 'gemini' && p.model) setGeminiModel(p.model)
        if (p.id === 'groq' && p.model) setGroqModel(p.model)
        if (p.id === 'ollama') {
          if (p.model) setOllamaModel(p.model)
          if (p.base_url) setOllamaUrl(p.base_url)
        }
      }
    })
  }, [])

  const handleSave = async (e) => {
    e.preventDefault()
    setSavedMsg('')
    const { data } = await updateSettings({
      default_provider: defaultProvider,
      gemini_model: geminiModel,
      groq_model: groqModel,
      ollama_model: ollamaModel,
      ollama_base_url: ollamaUrl,
      gemini_api_key: geminiKey || null,
      groq_api_key: groqKey || null,
      max_migration_retries: Number(maxRetries),
    })
    setConfig(data)
    setGeminiKey('')
    setGroqKey('')
    setSavedMsg('Settings saved securely on backend (API keys are never returned to frontend).')
  }

  const handleTest = async (providerId) => {
    const payload = { provider: providerId }
    if (providerId === 'gemini') {
      payload.model = geminiModel
      if (geminiKey) payload.api_key = geminiKey
    } else if (providerId === 'groq') {
      payload.model = groqModel
      if (groqKey) payload.api_key = groqKey
    } else if (providerId === 'ollama') {
      payload.model = ollamaModel
      payload.base_url = ollamaUrl
    }
    const { data } = await testProvider(payload)
    setTestResults((prev) => ({ ...prev, [providerId]: data }))
  }

  return (
    <div className="flex-1 flex flex-col">
      <Header
        title="Settings & AI Providers"
        subtitle="Configure Gemini, Groq, Ollama, offline deterministic engine, and retry limits"
      />
      <main className="p-6 max-w-4xl space-y-6">
        <form onSubmit={handleSave} className="bg-surface-900 border border-surface-700 rounded-xl p-6 space-y-5">
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div>
              <label className="block text-xs text-ivory-400 mb-1">Default AI Provider</label>
              <select
                value={defaultProvider}
                onChange={(e) => setDefaultProvider(e.target.value)}
                className="w-full px-3 py-2 rounded-lg bg-surface-800 border border-surface-700 text-sm text-ivory-100"
              >
                <option value="deterministic">Deterministic AST/LibCST (Offline)</option>
                <option value="gemini">Google Gemini</option>
                <option value="groq">Groq Cloud</option>
                <option value="ollama">Ollama (Local)</option>
              </select>
            </div>
            <div>
              <label className="block text-xs text-ivory-400 mb-1">Max Self-Correction Retries</label>
              <input
                type="number"
                min={1}
                max={5}
                value={maxRetries}
                onChange={(e) => setMaxRetries(e.target.value)}
                className="w-full px-3 py-2 rounded-lg bg-surface-800 border border-surface-700 text-sm text-ivory-100"
              />
            </div>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-4 pt-2 border-t border-surface-700">
            <div>
              <label className="block text-xs text-ivory-400 mb-1">Gemini Model</label>
              <input
                type="text"
                value={geminiModel}
                onChange={(e) => setGeminiModel(e.target.value)}
                className="w-full px-3 py-2 rounded-lg bg-surface-800 border border-surface-700 text-sm text-ivory-100"
              />
            </div>
            <div>
              <label className="block text-xs text-ivory-400 mb-1">Gemini API Key (leave blank to keep existing)</label>
              <input
                type="password"
                placeholder="AIza..."
                value={geminiKey}
                onChange={(e) => setGeminiKey(e.target.value)}
                className="w-full px-3 py-2 rounded-lg bg-surface-800 border border-surface-700 text-sm text-ivory-100"
              />
            </div>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-4 pt-2 border-t border-surface-700">
            <div>
              <label className="block text-xs text-ivory-400 mb-1">Groq Model</label>
              <input
                type="text"
                value={groqModel}
                onChange={(e) => setGroqModel(e.target.value)}
                className="w-full px-3 py-2 rounded-lg bg-surface-800 border border-surface-700 text-sm text-ivory-100"
              />
            </div>
            <div>
              <label className="block text-xs text-ivory-400 mb-1">Groq API Key (leave blank to keep existing)</label>
              <input
                type="password"
                placeholder="gsk_..."
                value={groqKey}
                onChange={(e) => setGroqKey(e.target.value)}
                className="w-full px-3 py-2 rounded-lg bg-surface-800 border border-surface-700 text-sm text-ivory-100"
              />
            </div>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-4 pt-2 border-t border-surface-700">
            <div>
              <label className="block text-xs text-ivory-400 mb-1">Ollama Base URL</label>
              <input
                type="text"
                value={ollamaUrl}
                onChange={(e) => setOllamaUrl(e.target.value)}
                className="w-full px-3 py-2 rounded-lg bg-surface-800 border border-surface-700 text-sm text-ivory-100"
              />
            </div>
            <div>
              <label className="block text-xs text-ivory-400 mb-1">Ollama Model</label>
              <input
                type="text"
                value={ollamaModel}
                onChange={(e) => setOllamaModel(e.target.value)}
                className="w-full px-3 py-2 rounded-lg bg-surface-800 border border-surface-700 text-sm text-ivory-100"
              />
            </div>
          </div>

          <div className="flex items-center gap-3">
            <button
              type="submit"
              className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-terracotta-600 hover:bg-terracotta-500 text-ivory-100 text-sm font-medium"
            >
              <Save className="w-4 h-4" /> Save Configuration
            </button>
            {savedMsg && <span className="text-xs text-sage-400">{savedMsg}</span>}
          </div>
        </form>

        <div className="bg-surface-900 border border-surface-700 rounded-xl p-6 space-y-3">
          <h2 className="text-sm font-semibold text-ivory-100">Provider Connection Tests</h2>
          <div className="space-y-2.5">
            {(config?.providers || []).map((p) => {
              const res = testResults[p.id]
              return (
                <div
                  key={p.id}
                  className="p-3.5 rounded-lg bg-surface-950 border border-surface-700 flex flex-wrap items-center justify-between gap-3"
                >
                  <div>
                    <div className="text-xs font-semibold text-ivory-200">{p.name}</div>
                    <div className="text-xs text-ivory-400 mt-0.5">
                      {res ? res.message : p.message}
                    </div>
                  </div>
                  <div className="flex items-center gap-3">
                    {res &&
                      (res.connected ? (
                        <CheckCircle2 className="w-4 h-4 text-sage-400" />
                      ) : (
                        <XCircle className="w-4 h-4 text-coral-400" />
                      ))}
                    <button
                      type="button"
                      onClick={() => handleTest(p.id)}
                      className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-surface-800 hover:bg-surface-700 border border-surface-700 text-xs text-ivory-200"
                    >
                      <FlaskConical className="w-3.5 h-3.5" /> Test Connection
                    </button>
                  </div>
                </div>
              )
            })}
          </div>
        </div>
      </main>
    </div>
  )
}
