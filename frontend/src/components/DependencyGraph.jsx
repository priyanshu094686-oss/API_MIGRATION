import { GitFork, AlertTriangle } from 'lucide-react'

export default function DependencyGraph({ graph }) {
  if (!graph) return null
  const nodes = graph.nodes || []
  const edges = graph.edges || []

  const impactColor = {
    LOW: 'bg-sage-500/15 text-sage-400 border-sage-500/30',
    MEDIUM: 'bg-ochre-500/15 text-ochre-400 border-ochre-500/30',
    HIGH: 'bg-terracotta-500/15 text-terracotta-400 border-terracotta-500/30',
    CRITICAL: 'bg-coral-500/15 text-coral-400 border-coral-500/30',
  }[graph.impact_rating || 'LOW']

  return (
    <div className="bg-surface-900 border border-surface-700 rounded-xl p-5 space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2">
          <GitFork className="w-4 h-4 text-sage-400" />
          <h3 className="text-sm font-semibold text-ivory-100">Static Dependency Impact Graph</h3>
        </div>
        <span className={`px-2.5 py-1 rounded-full text-xs font-semibold border ${impactColor}`}>
          IMPACT: {graph.impact_rating || 'LOW'}
        </span>
      </div>

      <div className="grid grid-cols-2 md:grid-cols-4 gap-3 text-xs">
        <div className="bg-surface-950 border border-surface-700 rounded-lg p-3">
          <div className="text-ivory-400">Files Analysed</div>
          <div className="text-lg font-bold text-ivory-100 mt-1">{graph.total_files_analysed || 0}</div>
        </div>
        <div className="bg-surface-950 border border-surface-700 rounded-lg p-3">
          <div className="text-ivory-400">Affected Files</div>
          <div className="text-lg font-bold text-ochre-400 mt-1">{graph.total_affected_files || 0}</div>
        </div>
        <div className="bg-surface-950 border border-surface-700 rounded-lg p-3">
          <div className="text-ivory-400">Deprecated Calls</div>
          <div className="text-lg font-bold text-coral-400 mt-1">{graph.deprecated_calls_count || 0}</div>
        </div>
        <div className="bg-surface-950 border border-surface-700 rounded-lg p-3">
          <div className="text-ivory-400">Downstream Modules</div>
          <div className="text-lg font-bold text-terracotta-400 mt-1">
            {(graph.downstream_affected_files || []).length}
          </div>
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        <div>
          <div className="text-xs font-medium text-ivory-400 mb-2">Modules ({nodes.length})</div>
          <div className="space-y-1.5 max-h-56 overflow-y-auto">
            {nodes.map((n) => (
              <div
                key={n.id}
                className={`px-3 py-2 rounded-lg border text-xs flex items-center justify-between ${
                  n.affected
                    ? 'bg-coral-500/10 border-coral-500/30 text-coral-300'
                    : n.downstream
                    ? 'bg-ochre-500/10 border-ochre-500/30 text-ochre-300'
                    : 'bg-surface-950 border-surface-700 text-ivory-300'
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
          <div className="text-xs font-medium text-ivory-400 mb-2">Import Edges ({edges.length})</div>
          <div className="space-y-1.5 max-h-56 overflow-y-auto">
            {edges.length === 0 ? (
              <div className="text-xs text-ivory-500 p-3 bg-surface-950 rounded-lg border border-surface-700">
                No internal cross-module import edges detected.
              </div>
            ) : (
              edges.map((e, idx) => (
                <div
                  key={idx}
                  className="px-3 py-2 rounded-lg bg-surface-950 border border-surface-700 text-xs font-mono text-ivory-300 flex items-center gap-2"
                >
                  <span className="truncate">{e.source}</span>
                  <span className="text-sage-400">→</span>
                  <span className="truncate">{e.target}</span>
                </div>
              ))
            )}
          </div>
        </div>
      </div>

      {graph.note && (
        <div className="flex items-center gap-2 text-xs text-ivory-500">
          <AlertTriangle className="w-3.5 h-3.5 shrink-0" />
          <span>{graph.note}</span>
        </div>
      )}
    </div>
  )
}
