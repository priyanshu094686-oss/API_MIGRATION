export default function StatCard({ title, value, subtitle, icon: Icon, accent = 'emerald' }) {
  const accents = {
    emerald: 'text-emerald-400 bg-emerald-500/10 border-emerald-500/20',
    blue: 'text-sky-400 bg-sky-500/10 border-sky-500/20',
    amber: 'text-amber-400 bg-amber-500/10 border-amber-500/20',
    rose: 'text-rose-400 bg-rose-500/10 border-rose-500/20',
  }

  return (
    <div className="bg-surface-900 border border-slate-800/80 rounded-xl p-5 flex items-start justify-between">
      <div>
        <div className="text-xs font-medium uppercase tracking-wider text-slate-400">{title}</div>
        <div className="mt-2 text-2xl font-bold text-slate-100">{value}</div>
        {subtitle && <div className="mt-1 text-xs text-slate-500">{subtitle}</div>}
      </div>
      {Icon && (
        <div className={`p-2.5 rounded-lg border ${accents[accent] || accents.emerald}`}>
          <Icon className="w-5 h-5" />
        </div>
      )}
    </div>
  )
}
