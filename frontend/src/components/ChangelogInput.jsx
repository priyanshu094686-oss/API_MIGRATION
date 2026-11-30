import { useState, useEffect } from 'react'
import { FileText, Link2, Upload, Loader2 } from 'lucide-react'
import { analyseChangelog, uploadChangelogFile } from '../services/api'

export default function ChangelogInput({ initialText = '', provider = 'deterministic', onAnalysed }) {
  const [text, setText] = useState(initialText)
  const [docUrl, setDocUrl] = useState('')
  const [library, setLibrary] = useState('')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    if (initialText) setText(initialText)
  }, [initialText])

  const handleAnalyse = async () => {
    if (!text.trim() && !docUrl.trim()) {
      setError('Paste changelog text or provide a documentation URL.')
      return
    }
    setLoading(true)
    setError('')
    try {
      const { data } = await analyseChangelog({
        changelog_text: text.trim() || null,
        doc_url: docUrl.trim() || null,
        library: library.trim() || null,
        provider,
      })
      onAnalysed(data)
    } catch (err) {
      setError(err.response?.data?.detail || 'Failed to analyse changelog.')
    } finally {
      setLoading(false)
    }
  }

  const handleFileUpload = async (e) => {
    const file = e.target.files?.[0]
    if (!file) return
    setLoading(true)
    setError('')
    try {
      const { data } = await uploadChangelogFile(file, library.trim() || null, provider)
      onAnalysed(data)
    } catch (err) {
      setError(err.response?.data?.detail || 'Failed to upload changelog file.')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="bg-surface-900 border border-slate-800 rounded-xl p-5 space-y-4">
      <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
        <div>
          <label className="block text-xs text-slate-400 mb-1">Library Name (optional)</label>
          <input
            type="text"
            placeholder="e.g. payflow_sdk"
            value={library}
            onChange={(e) => setLibrary(e.target.value)}
            className="w-full px-3 py-2 rounded-lg bg-surface-800 border border-slate-700 text-sm text-slate-100"
          />
        </div>
        <div>
          <label className="block text-xs text-slate-400 mb-1">Documentation URL (optional)</label>
          <div className="relative">
            <Link2 className="w-4 h-4 text-slate-500 absolute left-3 top-2.5" />
            <input
              type="url"
              placeholder="https://docs.example.com/changelog.md"
              value={docUrl}
              onChange={(e) => setDocUrl(e.target.value)}
              className="w-full pl-9 pr-3 py-2 rounded-lg bg-surface-800 border border-slate-700 text-sm text-slate-100"
            />
          </div>
        </div>
      </div>

      <div>
        <label className="block text-xs text-slate-400 mb-1">Changelog / Release Notes (Markdown or Text)</label>
        <textarea
          rows={8}
          value={text}
          onChange={(e) => setText(e.target.value)}
          placeholder="- `client.old_method` -> `client.new_method`&#10;  - Parameter `name` renamed to `user_name`"
          className="w-full px-3 py-2 rounded-lg bg-surface-950 border border-slate-700 font-mono text-xs text-slate-200 focus:outline-none focus:border-emerald-500"
        />
      </div>

      <div className="flex flex-wrap items-center gap-3">
        <button
          type="button"
          disabled={loading}
          onClick={handleAnalyse}
          className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-white text-sm font-medium disabled:opacity-50"
        >
          {loading ? <Loader2 className="w-4 h-4 animate-spin" /> : <FileText className="w-4 h-4" />}
          Analyse Changelog
        </button>

        <label className="inline-flex items-center gap-2 px-3 py-2 rounded-lg bg-surface-800 hover:bg-surface-700 border border-slate-700 text-xs text-slate-300 cursor-pointer">
          <Upload className="w-3.5 h-3.5" />
          Upload .md / .txt
          <input type="file" accept=".md,.txt,.rst" onChange={handleFileUpload} className="hidden" />
        </label>
      </div>

      {error && (
        <div className="p-3 rounded-lg bg-rose-500/10 border border-rose-500/30 text-xs text-rose-300">
          {error}
        </div>
      )}
    </div>
  )
}
