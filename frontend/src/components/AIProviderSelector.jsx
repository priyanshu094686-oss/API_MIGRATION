import { useEffect, useState } from 'react'
import { Cpu, CheckCircle2, AlertCircle } from 'lucide-react'
import { getProviders } from '../services/api'

export default function AIProviderSelector({ selectedProvider, onSelect }) {
  const [providers, setProviders] = useState([])

  useEffect(() => {
    getProviders()
      .then((res) => setProviders(res.data.providers || []))
      .catch(() => {})
  }, [])

  return (
    <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
      {providers.map((p) => {
        const active = selectedProvider === p.id
        return (
          <button
            key={p.id}
            type="button"
            onClick={() => onSelect(p.id, p.model)}
            className={`text-left p-4 rounded-xl border transition ${
              active
                ? 'bg-emerald-500/10 border-emerald-500/40'
                : 'bg-surface-900 border-slate-800 hover:border-slate-700'
            }`}
          >
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2 font-medium text-sm text-slate-100">
                <Cpu className="w-4 h-4 text-emerald-400" />
                {p.name}
              </div>
              {p.connected || p.id === 'deterministic' ? (
                <CheckCircle2 className="w-4 h-4 text-emerald-400" />
              ) : (
                <AlertCircle className="w-4 h-4 text-amber-400" />
              )}
            </div>
            <div className="mt-1 text-xs text-slate-400 font-mono">{p.model}</div>
            <div className="mt-1.5 text-xs text-slate-500">{p.message}</div>
          </button>
        )
      })}
    </div>
  )
}
