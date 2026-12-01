export default function StatCard({ title, value, subtitle, icon: Icon, accent = 'emerald' }) {
  const accents = {
    emerald: 'text-sage-400 bg-sage-500/10 border-sage-500/20',
    blue: 'text-terracotta-400 bg-terracotta-500/10 border-terracotta-500/20',
    amber: 'text-ochre-400 bg-ochre-500/10 border-ochre-500/20',
    rose: 'text-coral-400 bg-coral-500/10 border-coral-500/20',
  }

  return (
    <div className="bg-surface-900 border border-surface-700/80 rounded-xl p-5 flex items-start justify-between">
      <div>
        <div className="text-xs font-medium uppercase tracking-wider text-ivory-400">{title}</div>
        <div className="mt-2 text-2xl font-bold text-ivory-100">{value}</div>
        {subtitle && <div className="mt-1 text-xs text-ivory-500">{subtitle}</div>}
      </div>
      {Icon && (
        <div className={`p-2.5 rounded-lg border ${accents[accent] || accents.emerald}`}>
          <Icon className="w-5 h-5" />
        </div>
      )}
    </div>
  )
}
