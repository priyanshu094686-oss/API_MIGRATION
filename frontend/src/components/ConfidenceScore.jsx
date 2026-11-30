import { Shield } from 'lucide-react'

export default function ConfidenceScore({ score = 0, label = 'UNVERIFIED', breakdown = {} }) {
  const color =
    score >= 85
      ? 'text-emerald-400 border-emerald-500/30 bg-emerald-500/10'
      : score >= 65
      ? 'text-amber-400 border-amber-500/30 bg-amber-500/10'
      : 'text-rose-400 border-rose-500/30 bg-rose-500/10'

  return (
    <div className="bg-surface-900 border border-slate-800 rounded-xl p-5 space-y-4">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2">
          <Shield className="w-4 h-4 text-emerald-400" />
          <h3 className="text-sm font-semibold text-slate-100">Migration Confidence Score</h3>
        </div>
        <div className={`px-3 py-1 rounded-full border text-xs font-bold ${color}`}>
          {score}/100 — {label}
        </div>
      </div>

      <div className="grid grid-cols-2 md:grid-cols-5 gap-2.5">
        {Object.entries(breakdown).map(([key, val]) => (
          <div key={key} className="bg-surface-950 border border-slate-800 rounded-lg p-3">
            <div className="text-[11px] text-slate-400 capitalize">{key.replace(/_/g, ' ')}</div>
            <div className="mt-1 text-sm font-bold text-slate-100">
              {val.score} <span className="text-xs font-normal text-slate-500">/ {val.max}</span>
            </div>
          </div>
        ))}
      </div>
    </div>
  )
}
