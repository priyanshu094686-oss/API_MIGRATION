import { useEffect, useRef, useState } from 'react'
import {
  MessageSquare,
  Mic,
  MicOff,
  Send,
  Volume2,
  VolumeX,
  Wrench,
  Loader2,
  Code2,
  CheckCircle2,
} from 'lucide-react'
import Header from '../components/Header'
import {
  listMigrations,
  listRepositories,
  chatWithAssistant,
  applyAssistantFix,
} from '../services/api'

const QUICK_PROMPTS = [
  'What is the problem in this code?',
  'Where was the problem found?',
  'How do I resolve this?',
  'Is this migration good and safe?',
  'Give me alternative solutions',
  'Fix the code for me',
]

export default function Assistant() {
  const [migrations, setMigrations] = useState([])
  const [repos, setRepos] = useState([])
  const [selectedMigId, setSelectedMigId] = useState('')
  const [selectedRepoId, setSelectedRepoId] = useState('')
  const [provider, setProvider] = useState('ollama')
  const [codeSnippet, setCodeSnippet] = useState('')
  const [showCodeBox, setShowCodeBox] = useState(false)

  const [messages, setMessages] = useState([
    {
      role: 'assistant',
      content:
        'Hi! I am your MigrationIQ Chat & Voice Assistant. Ask me in plain language what the problem is, where it was found, whether a migration is safe, for alternative solutions, or ask me to fix code.',
    },
  ])
  const [input, setInput] = useState('')
  const [loading, setLoading] = useState(false)
  const [listening, setListening] = useState(false)
  const [voiceOutput, setVoiceOutput] = useState(false)
  const [voiceError, setVoiceError] = useState('')
  const [appliedStatus, setAppliedStatus] = useState({})
  const recognitionRef = useRef(null)
  const endRef = useRef(null)

  useEffect(() => {
    listMigrations().then((res) => {
      const list = res.data || []
      setMigrations(list)
      if (list[0]) setSelectedMigId(list[0].migration_id)
    })
    listRepositories().then((res) => {
      const list = res.data || []
      setRepos(list)
      if (list[0]) setSelectedRepoId(list[0].repository_id)
    })
  }, [])

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages])

  const speakText = (text) => {
    if (!voiceOutput || !('speechSynthesis' in window)) return
    window.speechSynthesis.cancel()
    const clean = text.replace(/[`*#]/g, '').slice(0, 600)
    const utter = new SpeechSynthesisUtterance(clean)
    utter.rate = 1.02
    window.speechSynthesis.speak(utter)
  }

  const toggleVoiceInput = () => {
    setVoiceError('')
    const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition
    if (!SpeechRecognition) {
      setVoiceError('Voice input requires Chrome or Edge (Web Speech API not supported in this browser).')
      return
    }

    if (listening && recognitionRef.current) {
      recognitionRef.current.stop()
      setListening(false)
      return
    }

    const recognition = new SpeechRecognition()
    recognition.lang = 'en-US'
    recognition.interimResults = false
    recognition.maxAlternatives = 1

    recognition.onresult = (event) => {
      const transcript = event.results[0][0].transcript
      setInput((prev) => (prev ? `${prev} ${transcript}` : transcript))
      setListening(false)
    }
    recognition.onerror = (event) => {
      setVoiceError(`Microphone error: ${event.error}`)
      setListening(false)
    }
    recognition.onend = () => setListening(false)

    recognitionRef.current = recognition
    recognition.start()
    setListening(true)
  }

  const sendMessage = async (textToSend) => {
    const query = (textToSend ?? input).trim()
    if (!query || loading) return

    const userMsg = { role: 'user', content: query }
    const nextMessages = [...messages, userMsg]
    setMessages(nextMessages)
    if (textToSend === undefined) setInput('')
    setLoading(true)

    try {
      const { data } = await chatWithAssistant({
        message: query,
        migration_id: selectedMigId || null,
        repository_id: selectedRepoId || null,
        code_snippet: codeSnippet.trim() || null,
        provider,
        history: nextMessages.slice(-6).map((m) => ({ role: m.role, content: m.content })),
      })

      const botMsg = {
        role: 'assistant',
        content: data.reply,
        provider_used: data.provider_used,
        model_used: data.model_used,
        proposed_fix: data.proposed_fix,
      }
      setMessages((prev) => [...prev, botMsg])
      speakText(data.reply)
    } catch (err) {
      setMessages((prev) => [
        ...prev,
        {
          role: 'assistant',
          content: err.response?.data?.detail || 'Failed to reach the assistant backend.',
        },
      ])
    } finally {
      setLoading(false)
    }
  }

  const handleApplyFix = async (msgIdx, fix) => {
    if (!selectedMigId) {
      setAppliedStatus((prev) => ({ ...prev, [msgIdx]: 'Select a migration above to apply fixes.' }))
      return
    }
    try {
      const { data } = await applyAssistantFix({
        migration_id: selectedMigId,
        file_path: fix.file_path,
        fixed_code: fix.fixed_code,
        explanation: fix.explanation,
      })
      setAppliedStatus((prev) => ({ ...prev, [msgIdx]: data.message }))
    } catch (err) {
      setAppliedStatus((prev) => ({
        ...prev,
        [msgIdx]: err.response?.data?.detail || 'Validation failed; fix not applied.',
      }))
    }
  }

  return (
    <div className="flex-1 flex flex-col">
      <Header
        title="AI Chat & Voice Assistant"
        subtitle="Ask questions in plain language, speak via microphone, get alternatives, and apply validated code fixes"
      />

      <main className="p-6 flex-1 flex flex-col gap-4 max-w-5xl w-full mx-auto">
        {/* Context Controls */}
        <div className="bg-surface-900 border border-surface-700 rounded-xl p-4 grid grid-cols-1 md:grid-cols-4 gap-3 items-end">
          <div>
            <label className="block text-xs text-ivory-400 mb-1">Migration Context</label>
            <select
              value={selectedMigId}
              onChange={(e) => setSelectedMigId(e.target.value)}
              className="w-full px-3 py-2 rounded-lg bg-surface-800 border border-surface-700 text-xs text-ivory-100"
            >
              <option value="">None</option>
              {migrations.map((m) => (
                <option key={m.migration_id} value={m.migration_id}>
                  {m.repository_name} ({m.library})
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-xs text-ivory-400 mb-1">Repository Context</label>
            <select
              value={selectedRepoId}
              onChange={(e) => setSelectedRepoId(e.target.value)}
              className="w-full px-3 py-2 rounded-lg bg-surface-800 border border-surface-700 text-xs text-ivory-100"
            >
              <option value="">None</option>
              {repos.map((r) => (
                <option key={r.repository_id} value={r.repository_id}>
                  {r.name} ({r.source_type})
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-xs text-ivory-400 mb-1">AI Provider</label>
            <select
              value={provider}
              onChange={(e) => setProvider(e.target.value)}
              className="w-full px-3 py-2 rounded-lg bg-surface-800 border border-surface-700 text-xs text-ivory-100"
            >
              <option value="ollama">Ollama (qwen2.5-coder:1.5b)</option>
              <option value="gemini">Google Gemini (3.8-flash)</option>
              <option value="groq">Groq Cloud</option>
              <option value="deterministic">Deterministic (Offline)</option>
            </select>
          </div>

          <div className="flex gap-2">
            <button
              type="button"
              onClick={() => setShowCodeBox((v) => !v)}
              className="flex-1 inline-flex items-center justify-center gap-1.5 px-3 py-2 rounded-lg bg-surface-800 hover:bg-surface-700 border border-surface-700 text-xs text-ivory-200"
            >
              <Code2 className="w-3.5 h-3.5" /> {showCodeBox ? 'Hide Code' : 'Paste Code'}
            </button>
            <button
              type="button"
              onClick={() => {
                if (voiceOutput && 'speechSynthesis' in window) window.speechSynthesis.cancel()
                setVoiceOutput((v) => !v)
              }}
              title="Toggle voice replies (Text-to-Speech)"
              className={`px-3 py-2 rounded-lg border text-xs inline-flex items-center gap-1.5 ${
                voiceOutput
                  ? 'bg-sage-500/15 border-sage-500/30 text-sage-400'
                  : 'bg-surface-800 border-surface-700 text-ivory-400'
              }`}
            >
              {voiceOutput ? <Volume2 className="w-4 h-4" /> : <VolumeX className="w-4 h-4" />}
            </button>
          </div>
        </div>

        {showCodeBox && (
          <textarea
            rows={5}
            value={codeSnippet}
            onChange={(e) => setCodeSnippet(e.target.value)}
            placeholder="Paste any code snippet here so the assistant can inspect, review, or fix it..."
            className="w-full p-3 rounded-xl bg-surface-900 border border-surface-700 font-mono text-xs text-ivory-100"
          />
        )}

        {/* Quick Prompts */}
        <div className="flex flex-wrap gap-2">
          {QUICK_PROMPTS.map((qp) => (
            <button
              key={qp}
              type="button"
              onClick={() => sendMessage(qp)}
              className="px-3 py-1.5 rounded-full bg-surface-900 hover:bg-surface-800 border border-surface-700 text-xs text-ivory-300 transition"
            >
              {qp}
            </button>
          ))}
        </div>

        {/* Chat History */}
        <div className="flex-1 bg-surface-900 border border-surface-700 rounded-xl p-5 space-y-4 overflow-y-auto min-h-[340px] max-h-[520px]">
          {messages.map((m, idx) => (
            <div
              key={idx}
              className={`flex flex-col ${m.role === 'user' ? 'items-end' : 'items-start'}`}
            >
              <div
                className={`max-w-[85%] rounded-xl px-4 py-3 text-xs leading-relaxed space-y-2 ${
                  m.role === 'user'
                    ? 'bg-terracotta-600/25 border border-terracotta-500/30 text-ivory-100'
                    : 'bg-surface-950 border border-surface-700 text-ivory-200'
                }`}
              >
                <div className="flex items-center gap-2 text-[11px] text-ivory-400">
                  <MessageSquare className="w-3 h-3" />
                  <span>{m.role === 'user' ? 'You' : `Assistant (${m.model_used || 'ready'})`}</span>
                </div>
                <div className="whitespace-pre-wrap">{m.content}</div>

                {m.proposed_fix && (
                  <div className="mt-3 pt-3 border-t border-surface-700 space-y-2">
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-mono text-sage-400">
                        Proposed Fix: {m.proposed_fix.file_path}
                      </span>
                      <button
                        type="button"
                        onClick={() => handleApplyFix(idx, m.proposed_fix)}
                        className="inline-flex items-center gap-1.5 px-3 py-1 rounded-lg bg-terracotta-600 hover:bg-terracotta-500 text-ivory-100 text-xs font-medium"
                      >
                        <Wrench className="w-3.5 h-3.5" /> Apply Fix to Workspace
                      </button>
                    </div>
                    <pre className="p-2.5 rounded bg-surface-900 border border-surface-700 font-mono text-[11px] overflow-x-auto text-ivory-300">
                      {m.proposed_fix.unified_diff || m.proposed_fix.fixed_code}
                    </pre>
                    {appliedStatus[idx] && (
                      <div className="flex items-center gap-1.5 text-sage-400 text-[11px]">
                        <CheckCircle2 className="w-3.5 h-3.5" /> {appliedStatus[idx]}
                      </div>
                    )}
                  </div>
                )}
              </div>
            </div>
          ))}
          {loading && (
            <div className="flex items-center gap-2 text-xs text-ivory-400">
              <Loader2 className="w-4 h-4 animate-spin text-terracotta-400" />
              Thinking...
            </div>
          )}
          <div ref={endRef} />
        </div>

        {voiceError && (
          <div className="p-2.5 rounded-lg bg-coral-500/10 border border-coral-500/30 text-xs text-coral-300">
            {voiceError}
          </div>
        )}

        {/* Input Bar */}
        <form
          onSubmit={(e) => {
            e.preventDefault()
            sendMessage()
          }}
          className="flex items-center gap-2"
        >
          <button
            type="button"
            onClick={toggleVoiceInput}
            title={listening ? 'Stop listening' : 'Speak with microphone'}
            className={`p-3 rounded-xl border transition ${
              listening
                ? 'bg-coral-500/20 border-coral-500/40 text-coral-300 animate-pulse'
                : 'bg-surface-900 hover:bg-surface-800 border-surface-700 text-ivory-300'
            }`}
          >
            {listening ? <MicOff className="w-4 h-4" /> : <Mic className="w-4 h-4" />}
          </button>

          <input
            type="text"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="Ask in normal language: 'What is the problem?', 'Where was it found?', 'Is it safe?', 'Fix the code'..."
            className="flex-1 px-4 py-3 rounded-xl bg-surface-900 border border-surface-700 text-sm text-ivory-100 focus:outline-none focus:border-terracotta-500"
          />

          <button
            type="submit"
            disabled={loading || !input.trim()}
            className="inline-flex items-center gap-2 px-5 py-3 rounded-xl bg-terracotta-600 hover:bg-terracotta-500 text-ivory-100 text-sm font-medium disabled:opacity-50"
          >
            <Send className="w-4 h-4" /> Send
          </button>
        </form>
      </main>
    </div>
  )
}
