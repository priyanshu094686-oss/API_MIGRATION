import { useState } from 'react'
import Header from '../components/Header'
import ChangelogInput from '../components/ChangelogInput'

export default function ChangelogAnalyser() {
  const [result, setResult] = useState(null)

  return (
    <div className="flex-1 flex flex-col">
      <Header
        title="Changelog Analyser"
        subtitle="Extract structured breaking API changes, renamed parameters, and documentation evidence"
      />
      <main className="p-6 space-y-6">
        <ChangelogInput onAnalysed={setResult} />

        {result && (
          <div className="bg-surface-900 border border-slate-800 rounded-xl p-5 space-y-4">
            <div className="flex items-center justify-between">
              <h2 className="text-sm font-semibold text-slate-100">
                Structured Migration Rules — <code className="text-emerald-400">{result.library}</code>
              </h2>
              <span className="text-xs text-slate-400">
                {result.old_version || '?'} → {result.new_version || '?'}
              </span>
            </div>

            <div className="space-y-2.5">
              {(result.changes || []).map((c, idx) => (
                <div key={idx} className="p-3.5 rounded-lg bg-surface-950 border border-slate-800 text-xs space-y-1.5">
                  <div className="flex items-center justify-between">
                    <span className="font-mono text-slate-100">
                      {c.old_api} → <span className="text-emerald-400">{c.new_api || 'REMOVED'}</span>
                    </span>
                    <span className="px-2 py-0.5 rounded bg-slate-800 text-slate-300">{c.change_type}</span>
                  </div>
                  <div className="text-slate-400">{c.description}</div>
                  {Object.keys(c.param_renames || {}).length > 0 && (
                    <div className="text-amber-400 font-mono">
                      Params: {JSON.stringify(c.param_renames)}
                    </div>
                  )}
                  <div className="text-slate-500">Evidence: {c.evidence}</div>
                </div>
              ))}
            </div>
          </div>
        )}
      </main>
    </div>
  )
}
