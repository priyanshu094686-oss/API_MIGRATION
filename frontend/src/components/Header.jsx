import { useEffect, useState } from 'react'
import { Activity, Cpu, Menu, ShieldCheck } from 'lucide-react'
import { healthCheck, getLLMHealth } from '../services/api'
import { useSidebar } from '../context/SidebarContext'

export default function Header({ title, subtitle }) {
  const [backendOnline, setBackendOnline] = useState(null)
  const [llmStatus, setLlmStatus] = useState(null)
  const { toggleSidebar } = useSidebar()

  useEffect(() => {
    healthCheck()
      .then(() => setBackendOnline(true))
      .catch(() => setBackendOnline(false))

    getLLMHealth()
      .then((res) => setLlmStatus(res.data))
      .catch(() => setLlmStatus(null))
  }, [])

  return (
    <header className="h-16 px-6 border-b border-surface-700/80 bg-surface-900/60 backdrop-blur flex items-center justify-between">
      <div className="flex items-center gap-3">
        <button
          type="button"
          onClick={toggleSidebar}
          title="Toggle navigation menu"
          aria-label="Toggle navigation menu"
          className="p-2 rounded-lg bg-surface-800 hover:bg-surface-700 border border-surface-700 text-ivory-200 transition-colors"
        >
          <Menu className="w-5 h-5" />
        </button>
        <div className="h-7 w-7 rounded-md bg-sage-500/15 border border-sage-500/30 flex items-center justify-center text-sage-400">
          <ShieldCheck className="w-4 h-4" />
        </div>
        <div>
          <h1 className="text-lg font-semibold text-ivory-100 leading-tight">{title}</h1>
          {subtitle && <p className="text-xs text-ivory-400">{subtitle}</p>}
        </div>
      </div>

      <div className="flex items-center gap-3">
        <div
          className={`flex items-center gap-2 px-3 py-1.5 rounded-full text-xs font-medium border ${
            llmStatus?.connected && llmStatus?.model_available
              ? 'bg-sage-500/10 text-sage-400 border-sage-500/30'
              : llmStatus?.connected
              ? 'bg-ochre-500/10 text-ochre-400 border-ochre-500/30'
              : 'bg-surface-800 text-ivory-400 border-surface-700'
          }`}
        >
          <Cpu className="w-3.5 h-3.5" />
          <span>
            {llmStatus?.connected
              ? `Ollama: ${llmStatus.model}${llmStatus.model_available ? '' : ' (missing)'}`
              : 'Ollama Offline'}
          </span>
        </div>

        <div
          className={`flex items-center gap-2 px-3 py-1.5 rounded-full text-xs font-medium border ${
            backendOnline === true
              ? 'bg-sage-500/10 text-sage-400 border-sage-500/30'
              : backendOnline === false
              ? 'bg-coral-500/10 text-coral-400 border-coral-500/30'
              : 'bg-surface-800 text-ivory-400 border-surface-700'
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
