import { useEffect, useState } from 'react'
import { Cpu, Loader2, CheckCircle2, AlertTriangle, Sparkles } from 'lucide-react'
import Header from '../components/Header'
import ChangelogInput from '../components/ChangelogInput'
import { analyzeWithLLM, getLLMHealth } from '../services/api'

const SAMPLE_CODE = `from acme_sdk import AcmeClient
from acme_sdk.utils import parse

def lookup_user(client: AcmeClient, user_id: str):
    return client.fetch_user(user_id)
`

const SAMPLE_CHANGELOG = `library: acme_sdk
old_version: "1.0"
new_version: "2.0"
changes:
  - old_api: acme_sdk.utils.parse
    new_api: acme_sdk.helpers.parse
    change_type: import_changed
    breaking: true
    description: "Moved parse helper from acme_sdk.utils to acme_sdk.helpers."
    evidence: "from acme_sdk.utils import parse -> from acme_sdk.helpers import parse"
  - old_api: client.fetch_user
    new_api: client.get_user
    change_type: renamed
    breaking: true
    description: "Renamed AcmeClient.fetch_user to AcmeClient.get_user."
    evidence: "client.fetch_user(...) -> client.get_user(...)"
`

export default function ChangelogAnalyser() {
  const [result, setResult] = useState(null)
  const [llmHealth, setLlmHealth] = useState(null)
  const [sourceCode, setSourceCode] = useState(SAMPLE_CODE)
  const [changelogText, setChangelogText] = useState(SAMPLE_CHANGELOG)
  const [aiResult, setAiResult] = useState(null)
  const [aiLoading, setAiLoading] = useState(false)
  const [aiError, setAiError] = useState('')

  const refreshHealth = () => {
    getLLMHealth()
      .then((res) => setLlmHealth(res.data))
      .catch(() => setLlmHealth({ connected: false, model: 'qwen2.5-coder:1.5b', message: 'Backend unreachable' }))
  }

  useEffect(() => {
    refreshHealth()
  }, [])

  const handleAiAnalyze = async () => {
    if (!sourceCode.trim() || !changelogText.trim()) {
      setAiError('Provide both Python source code and changelog content.')
      return
    }
    setAiLoading(true)
    setAiError('')
    try {
      const { data } = await analyzeWithLLM({
        source_code: sourceCode,
        changelog_content: changelogText,
        language: 'python',
      })
      setAiResult(data)
    } catch (err) {
      setAiError(err.response?.data?.detail || 'AI migration analysis failed.')
    } finally {
      setAiLoading(false)
    }
  }

  return (
    <div className="flex-1 flex flex-col">
      <Header
        title="Changelog & AI Analyser"
        subtitle="Extract structured breaking API changes and validate AI suggestions with Python AST"
      />
      <main className="p-6 space-y-6">
        <ChangelogInput onAnalysed={setResult} />

        {result && (
          <div className="bg-surface-900 border border-surface-700 rounded-xl p-5 space-y-4">
            <div className="flex items-center justify-between">
              <h2 className="text-sm font-semibold text-ivory-100">
                Structured Migration Rules — <code className="text-sage-400">{result.library}</code>
              </h2>
              <span className="text-xs text-ivory-400">
                {result.old_version || '?'} → {result.new_version || '?'}
              </span>
            </div>

            <div className="space-y-2.5">
              {(result.changes || []).map((c, idx) => (
                <div key={idx} className="p-3.5 rounded-lg bg-surface-950 border border-surface-700 text-xs space-y-1.5">
                  <div className="flex items-center justify-between">
                    <span className="font-mono text-ivory-100">
                      {c.old_api} → <span className="text-sage-400">{c.new_api || 'REMOVED'}</span>
                    </span>
                    <span className="px-2 py-0.5 rounded bg-surface-800 text-ivory-300">{c.change_type}</span>
                  </div>
                  <div className="text-ivory-400">{c.description}</div>
                  {Object.keys(c.param_renames || {}).length > 0 && (
                    <div className="text-ochre-400 font-mono">
                      Params: {JSON.stringify(c.param_renames)}
                    </div>
                  )}
                  <div className="text-ivory-500">Evidence: {c.evidence}</div>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* Ollama Qwen2.5-Coder AI Analysis Panel */}
        <div className="bg-surface-900 border border-surface-700 rounded-xl p-5 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-2">
              <Sparkles className="w-4 h-4 text-sage-400" />
              <h2 className="text-sm font-semibold text-ivory-100">
                AI Migration Analysis (Ollama Qwen + AST Verification)
              </h2>
            </div>
            <div className="flex items-center gap-2 text-xs">
              <span
                className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full border ${
                  llmHealth?.connected && llmHealth?.model_available
                    ? 'bg-sage-500/10 border-sage-500/30 text-sage-400'
                    : 'bg-ochre-500/10 border-ochre-500/30 text-ochre-400'
                }`}
              >
                <Cpu className="w-3.5 h-3.5" />
                {llmHealth?.model || 'qwen2.5-coder:1.5b'} — {llmHealth?.provider_status || 'checking'}
              </span>
              <button
                type="button"
                onClick={refreshHealth}
                className="px-2.5 py-1 rounded-lg bg-surface-800 hover:bg-surface-700 border border-surface-700 text-ivory-300"
              >
                Test Connection
              </button>
            </div>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
            <div>
              <label className="block text-xs text-ivory-400 mb-1">Python Source Code</label>
              <textarea
                rows={7}
                value={sourceCode}
                onChange={(e) => setSourceCode(e.target.value)}
                className="w-full p-3 rounded-lg bg-surface-950 border border-surface-700 font-mono text-xs text-ivory-200"
              />
            </div>
            <div>
              <label className="block text-xs text-ivory-400 mb-1">Changelog (YAML / Text)</label>
              <textarea
                rows={7}
                value={changelogText}
                onChange={(e) => setChangelogText(e.target.value)}
                className="w-full p-3 rounded-lg bg-surface-950 border border-surface-700 font-mono text-xs text-ivory-200"
              />
            </div>
          </div>

          <button
            type="button"
            disabled={aiLoading}
            onClick={handleAiAnalyze}
            className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-terracotta-600 hover:bg-terracotta-500 text-ivory-100 text-sm font-medium disabled:opacity-50"
          >
            {aiLoading ? <Loader2 className="w-4 h-4 animate-spin" /> : <Sparkles className="w-4 h-4" />}
            {aiLoading ? 'Analysing with Qwen2.5-Coder...' : 'Analyse with Qwen + AST'}
          </button>

          {aiError && (
            <div className="p-3 rounded-lg bg-coral-500/10 border border-coral-500/30 text-xs text-coral-300">
              {aiError}
            </div>
          )}

          {aiResult && (
            <div className="p-4 rounded-lg bg-surface-950 border border-surface-700 space-y-3 text-xs">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2 font-semibold text-ivory-100">
                  {aiResult.evidence_verified ? (
                    <CheckCircle2 className="w-4 h-4 text-sage-400" />
                  ) : (
                    <AlertTriangle className="w-4 h-4 text-ochre-400" />
                  )}
                  <span>
                    {aiResult.evidence_verified
                      ? 'Verified Against Changelog Evidence'
                      : 'Unverified AI Suggestion (Review Required)'}
                  </span>
                </div>
                <span className="px-2.5 py-0.5 rounded bg-sage-500/15 text-sage-400 font-semibold">
                  Confidence: {aiResult.confidence_estimate}%
                </span>
              </div>

              <div>
                <span className="text-ivory-400">Detected Deprecated APIs: </span>
                <span className="font-mono text-coral-300">
                  {(aiResult.detected_deprecated_apis || []).join(', ') || 'None'}
                </span>
              </div>
              <div>
                <span className="text-ivory-400">Suggested Replacement: </span>
                <code className="text-sage-400">{aiResult.suggested_replacement || 'N/A'}</code>
              </div>
              <div>
                <span className="text-ivory-400">Explanation: </span>
                <span className="text-ivory-200">{aiResult.explanation}</span>
              </div>
              <div>
                <span className="text-ivory-400">Migration Reasoning: </span>
                <span className="text-ivory-300">{aiResult.migration_reasoning}</span>
              </div>
              <div>
                <span className="text-ivory-400">Changelog Evidence: </span>
                <span className="text-sage-300">
                  {(aiResult.changelog_evidence || []).join(' | ') || 'None'}
                </span>
              </div>
            </div>
          )}
        </div>
      </main>
    </div>
  )
}
