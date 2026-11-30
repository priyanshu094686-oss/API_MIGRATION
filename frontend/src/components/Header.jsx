import { useEffect, useState } from 'react'
import { Activity } from 'lucide-react'
import { healthCheck } from '../services/api'

export default function Header({ title, subtitle }) {
  const [backendOnline, setBackendOnline] = useState(null)

  useEffect(() => {
    healthCheck()
      .then(() => setBackendOnline(true))
      .catch(() => setBackendOnline(false))
  }, [])

  return (
    <header className="h-16 px-6 border-b border-slate-800/80 bg-surface-900/60 backdrop-blur flex items-center justify-between">
      <div>
        <h1 className="text-lg font-semibold text-slate-100">{title}</h1>
        {subtitle && <p className="text-xs text-slate-400">{subtitle}</p>}
      </div>
      <div className="flex items-center gap-3">
        <div
          className={`flex items-center gap-2 px-3 py-1.5 rounded-full text-xs font-medium border ${
            backendOnline === true
              ? 'bg-emerald-500/10 text-emerald-400 border-emerald-500/30'
              : backendOnline === false
              ? 'bg-rose-500/10 text-rose-400 border-rose-500/30'
              : 'bg-slate-800 text-slate-400 border-slate-700'
          }`}
        >
          <Activity className="w-3.5 h-3.5" />
          <span>
            {backendOnline === true
              ? 'API Connected'
              : backendOnline === false
              ? 'API Offline'
              : 'Checking API...'}
          </span>
        </div>
      </div>
    </header>
  )
}
