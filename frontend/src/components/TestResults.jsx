import { CheckCircle2, XCircle, AlertTriangle, RefreshCw } from 'lucide-react'

export default function TestResults({ baselineTests, finalTests, correctionAttempts = [], regressionReport }) {
  const regStatus = regressionReport?.status || 'INCOMPLETE'
  const regBadge = {
    SAFE: 'bg-sage-500/15 text-sage-400 border-sage-500/30',
    WARNING: 'bg-ochre-500/15 text-ochre-400 border-ochre-500/30',
    FAILED: 'bg-coral-500/15 text-coral-400 border-coral-500/30',
  }[regStatus] || 'bg-surface-800 text-ivory-300 border-surface-700'

  return (
    <div className="space-y-4">
      <div className="bg-surface-900 border border-surface-700 rounded-xl p-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h3 className="text-sm font-semibold text-ivory-100">Automated Pytest & Regression Guardian</h3>
          <span className={`px-2.5 py-1 rounded-full text-xs font-semibold border ${regBadge}`}>
            REGRESSION: {regStatus}
          </span>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div className="bg-surface-950 border border-surface-700 rounded-lg p-4">
            <div className="text-xs font-medium text-ivory-400 mb-2">Baseline Tests (Before Migration)</div>
            {baselineTests?.tests_found ? (
              <div className="flex items-center gap-4 text-xs">
                <span className="text-ivory-200">Total: {baselineTests.total}</span>
                <span className="text-sage-400">Passed: {baselineTests.passed}</span>
                <span className="text-coral-400">Failed: {baselineTests.failed}</span>
                <span className="text-ochre-400">Skipped: {baselineTests.skipped}</span>
              </div>
            ) : (
              <div className="text-xs text-ochre-400 flex items-center gap-1.5">
                <AlertTriangle className="w-3.5 h-3.5" /> No baseline pytest tests found.
              </div>
            )}
          </div>

          <div className="bg-surface-950 border border-surface-700 rounded-lg p-4">
            <div className="text-xs font-medium text-ivory-400 mb-2">Final Migrated Tests</div>
            {finalTests?.tests_found ? (
              <div className="space-y-1.5">
                <div className="flex items-center gap-4 text-xs">
                  <span className="text-ivory-200">Total: {finalTests.total}</span>
                  <span className="text-sage-400">Passed: {finalTests.passed}</span>
                  <span className="text-coral-400">Failed: {finalTests.failed}</span>
                  <span className="text-ivory-400">{finalTests.duration_seconds}s</span>
                </div>
                <div className="text-[11px] text-ivory-500">
                  Execution mode: <code className="text-ivory-300">{finalTests.execution_mode}</code>
                </div>
              </div>
            ) : (
              <div className="text-xs text-ochre-400 flex items-center gap-1.5">
                <AlertTriangle className="w-3.5 h-3.5" /> No pytest suite discovered (syntax checks only).
              </div>
            )}
          </div>
        </div>

        {regressionReport?.note && (
          <p className="text-xs text-ivory-400">{regressionReport.note}</p>
        )}
      </div>

      {correctionAttempts.length > 0 && (
        <div className="bg-surface-900 border border-surface-700 rounded-xl p-5 space-y-3">
          <div className="flex items-center gap-2">
            <RefreshCw className="w-4 h-4 text-sage-400" />
            <h3 className="text-sm font-semibold text-ivory-100">
              Self-Correction Loop History ({correctionAttempts.length} attempt{correctionAttempts.length > 1 ? 's' : ''})
            </h3>
          </div>
          <div className="space-y-2.5">
            {correctionAttempts.map((att, idx) => (
              <div key={idx} className="bg-surface-950 border border-surface-700 rounded-lg p-3.5 space-y-2">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-semibold text-ivory-200">
                    Attempt #{att.attempt} — <code className="text-sage-400">{att.target_file || 'N/A'}</code>
                  </span>
                  <span
                    className={`inline-flex items-center gap-1 px-2 py-0.5 rounded text-xs font-medium ${
                      att.status === 'fixed'
                        ? 'bg-sage-500/15 text-sage-400'
                        : 'bg-coral-500/15 text-coral-400'
                    }`}
                  >
                    {att.status === 'fixed' ? (
                      <CheckCircle2 className="w-3 h-3" />
                    ) : (
                      <XCircle className="w-3 h-3" />
                    )}
                    {att.status}
                  </span>
                </div>
                <p className="text-xs text-ivory-300">{att.explanation}</p>
                {att.diff && (
                  <pre className="p-2.5 rounded bg-surface-900 border border-surface-700 text-[11px] font-mono text-ivory-300 overflow-x-auto">
                    {att.diff}
                  </pre>
                )}
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  )
}
