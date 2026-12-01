import { useEffect, useState } from 'react'
import { Activity, Cpu } from 'lucide-react'
import { healthCheck, getLLMHealth } from '../services/api'

export default function Header({ title, subtitle }) {
  const [backendOnline, setBackendOnline] = useState(null)
  const [llmStatus, setLlmStatus] = useState(null)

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
      <div>
        <h1 className="text-lg font-semibold text-ivory-100">{title}</h1>
        {subtitle && <p className="text-xs text-ivory-400">{subtitle}</p>}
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
