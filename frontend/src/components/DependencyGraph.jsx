import { GitFork, AlertTriangle } from 'lucide-react'

export default function DependencyGraph({ graph }) {
  if (!graph) return null
  const nodes = graph.nodes || []
  const edges = graph.edges || []

  const impactColor = {
    LOW: 'bg-emerald-500/15 text-emerald-400 border-emerald-500/30',
    MEDIUM: 'bg-amber-500/15 text-amber-400 border-amber-500/30',
    HIGH: 'bg-orange-500/15 text-orange-400 border-orange-500/30',
    CRITICAL: 'bg-rose-500/15 text-rose-400 border-rose-500/30',
  }[graph.impact_rating || 'LOW']

  return (
    <div className="bg-surface-900 border border-slate-800 rounded-xl p-5 space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2">
          <GitFork className="w-4 h-4 text-emerald-400" />
          <h3 className="text-sm font-semibold text-slate-100">Static Dependency Impact Graph</h3>
        </div>
        <span className={`px-2.5 py-1 rounded-full text-xs font-semibold border ${impactColor}`}>
          IMPACT: {graph.impact_rating || 'LOW'}
        </span>
      </div>

      <div className="grid grid-cols-2 md:grid-cols-4 gap-3 text-xs">
        <div className="bg-surface-950 border border-slate-800 rounded-lg p-3">
          <div className="text-slate-400">Files Analysed</div>
          <div className="text-lg font-bold text-slate-100 mt-1">{graph.total_files_analysed || 0}</div>
        </div>
        <div className="bg-surface-950 border border-slate-800 rounded-lg p-3">
          <div className="text-slate-400">Affected Files</div>
          <div className="text-lg font-bold text-amber-400 mt-1">{graph.total_affected_files || 0}</div>
        </div>
        <div className="bg-surface-950 border border-slate-800 rounded-lg p-3">
          <div className="text-slate-400">Deprecated Calls</div>
          <div className="text-lg font-bold text-rose-400 mt-1">{graph.deprecated_calls_count || 0}</div>
        </div>
        <div className="bg-surface-950 border border-slate-800 rounded-lg p-3">
          <div className="text-slate-400">Downstream Modules</div>
          <div className="text-lg font-bold text-sky-400 mt-1">
            {(graph.downstream_affected_files || []).length}
          </div>
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        <div>
          <div className="text-xs font-medium text-slate-400 mb-2">Modules ({nodes.length})</div>
          <div className="space-y-1.5 max-h-56 overflow-y-auto">
            {nodes.map((n) => (
              <div
                key={n.id}
                className={`px-3 py-2 rounded-lg border text-xs flex items-center justify-between ${
                  n.affected
                    ? 'bg-rose-500/10 border-rose-500/30 text-rose-200'
                    : n.downstream
                    ? 'bg-amber-500/10 border-amber-500/30 text-amber-200'
                    : 'bg-surface-950 border-slate-800 text-slate-300'
                }`}
              >
                <span className="font-mono truncate">{n.label}</span>
                <span className="shrink-0 ml-2 text-[11px]">
                  {n.affected
                    ? `${n.deprecated_count} deprecated`
                    : n.downstream
                    ? 'downstream'
                    : `${n.import_count} imports`}
                </span>
              </div>
            ))}
          </div>
        </div>

        <div>
          <div className="text-xs font-medium text-slate-400 mb-2">Import Edges ({edges.length})</div>
          <div className="space-y-1.5 max-h-56 overflow-y-auto">
            {edges.length === 0 ? (
              <div className="text-xs text-slate-500 p-3 bg-surface-950 rounded-lg border border-slate-800">
                No internal cross-module import edges detected.
              </div>
            ) : (
              edges.map((e, idx) => (
                <div
                  key={idx}
                  className="px-3 py-2 rounded-lg bg-surface-950 border border-slate-800 text-xs font-mono text-slate-300 flex items-center gap-2"
                >
                  <span className="truncate">{e.source}</span>
                  <span className="text-emerald-400">→</span>
                  <span className="truncate">{e.target}</span>
                </div>
              ))
            )}
          </div>
        </div>
      </div>

      {graph.note && (
        <div className="flex items-center gap-2 text-xs text-slate-500">
          <AlertTriangle className="w-3.5 h-3.5 shrink-0" />
          <span>{graph.note}</span>
        </div>
      )}
    </div>
  )
}
