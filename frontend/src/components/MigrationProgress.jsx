import { CheckCircle2, Circle, Loader2, XCircle } from 'lucide-react'

const STAGES = [
  { id: 'repository_reading', label: 'Repository Reading' },
  { id: 'changelog_analysis', label: 'Changelog Analysis' },
  { id: 'ast_scanning', label: 'AST Scanning' },
  { id: 'dependency_analysis', label: 'Dependency Analysis' },
  { id: 'baseline_testing', label: 'Baseline Pytest' },
  { id: 'patch_generation', label: 'Patch Generation' },
  { id: 'validation', label: 'AST Validation' },
  { id: 'test_execution', label: 'Test Execution' },
  { id: 'self_correction', label: 'Self-Correction Loop' },
  { id: 'final_reporting', label: 'Final Reporting' },
]

export default function MigrationProgress({ currentStage, progress = 0, status, logs = [] }) {
  const currentIdx = STAGES.findIndex((s) => s.id === currentStage)
  const isDone = status === 'completed' || status === 'completed_with_warnings'
  const isFailed = status === 'failed'

  return (
    <div className="bg-surface-900 border border-surface-700 rounded-xl p-5 space-y-4">
      <div className="flex items-center justify-between">
        <div>
          <h3 className="text-sm font-semibold text-ivory-100">Migration Pipeline Progress</h3>
          <p className="text-xs text-ivory-400">
            Stage: <span className="font-mono text-sage-400">{currentStage}</span> ({progress}%)
          </p>
        </div>
        <span
          className={`px-2.5 py-1 rounded-full text-xs font-medium ${
            isDone
              ? 'bg-sage-500/15 text-sage-400'
              : isFailed
              ? 'bg-coral-500/15 text-coral-400'
              : 'bg-terracotta-500/15 text-terracotta-400'
          }`}
        >
          {status || 'pending'}
        </span>
      </div>

      <div className="w-full bg-surface-950 rounded-full h-2 overflow-hidden border border-surface-700">
        <div
          className={`h-full transition-all duration-300 ${isFailed ? 'bg-coral-500' : 'bg-sage-400'}`}
          style={{ width: `${progress}%` }}
        />
      </div>

      <div className="grid grid-cols-2 md:grid-cols-5 gap-2">
        {STAGES.map((st, idx) => {
          const completed = isDone || (currentIdx > idx && currentIdx !== -1)
          const active = !isDone && !isFailed && st.id === currentStage
          return (
            <div
              key={st.id}
              className={`p-2.5 rounded-lg border text-xs flex items-center gap-2 ${
                completed
                  ? 'bg-sage-500/10 border-sage-500/30 text-sage-300'
                  : active
                  ? 'bg-terracotta-500/10 border-terracotta-500/30 text-terracotta-400'
                  : 'bg-surface-950 border-surface-700 text-ivory-500'
              }`}
            >
              {completed ? (
                <CheckCircle2 className="w-3.5 h-3.5 shrink-0 text-sage-400" />
              ) : active ? (
                <Loader2 className="w-3.5 h-3.5 shrink-0 animate-spin text-terracotta-400" />
              ) : isFailed && st.id === currentStage ? (
                <XCircle className="w-3.5 h-3.5 shrink-0 text-coral-400" />
              ) : (
                <Circle className="w-3.5 h-3.5 shrink-0" />
              )}
              <span className="truncate">{st.label}</span>
            </div>
          )
        })}
      </div>

      {logs.length > 0 && (
        <div className="bg-surface-950 border border-surface-700 rounded-lg p-3 max-h-40 overflow-y-auto font-mono text-xs space-y-1">
          {logs.map((l, i) => (
            <div key={i} className="text-ivory-300">
              <span className="text-ivory-500">[{l.progress}%]</span>{' '}
              <span className="text-sage-400">{l.stage}:</span> {l.message}
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
