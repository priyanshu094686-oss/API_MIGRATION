import { useState } from 'react'
import { DiffEditor } from '@monaco-editor/react'
import { Check, X, FileCode2 } from 'lucide-react'

export default function CodeDiffViewer({ patches = [], onApprove, onReject }) {
  const [selectedIdx, setSelectedIdx] = useState(0)

  if (!patches.length) {
    return (
      <div className="bg-surface-900 border border-slate-800 rounded-xl p-6 text-sm text-slate-400">
        No code patches generated.
      </div>
    )
  }

  const patch = patches[selectedIdx] || patches[0]

  return (
    <div className="bg-surface-900 border border-slate-800 rounded-xl overflow-hidden">
      <div className="border-b border-slate-800 px-4 py-3 flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2 overflow-x-auto">
          {patches.map((p, idx) => (
            <button
              key={p.id}
              type="button"
              onClick={() => setSelectedIdx(idx)}
              className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-mono border transition ${
                idx === selectedIdx
                  ? 'bg-emerald-500/15 border-emerald-500/30 text-emerald-300'
                  : 'bg-surface-800 border-slate-700 text-slate-300'
              }`}
            >
              <FileCode2 className="w-3.5 h-3.5" />
              {p.file_path}
              <span
                className={`ml-1 px-1.5 py-0.5 rounded text-[10px] ${
                  p.status === 'approved'
                    ? 'bg-emerald-500/20 text-emerald-300'
                    : p.status === 'rejected'
                    ? 'bg-rose-500/20 text-rose-300'
                    : 'bg-slate-700 text-slate-300'
                }`}
              >
                {p.status}
              </span>
            </button>
          ))}
        </div>

        {(onApprove || onReject) && (
          <div className="flex items-center gap-2">
            {onApprove && (
              <button
                type="button"
                onClick={() => onApprove(patch.id)}
                className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-white text-xs font-medium"
              >
                <Check className="w-3.5 h-3.5" /> Approve
              </button>
            )}
            {onReject && (
              <button
                type="button"
                onClick={() => onReject(patch.id)}
                className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-rose-600/80 hover:bg-rose-500 text-white text-xs font-medium"
              >
                <X className="w-3.5 h-3.5" /> Reject
              </button>
            )}
          </div>
        )}
      </div>

      <div className="p-4 bg-surface-950 border-b border-slate-800 space-y-1.5 text-xs">
        <div>
          <span className="text-slate-400 font-medium">Explanation: </span>
          <span className="text-slate-200">{patch.explanation}</span>
        </div>
        <div>
          <span className="text-slate-400 font-medium">Changelog Evidence: </span>
          <span className="text-emerald-400">{patch.evidence}</span>
        </div>
      </div>

      <div className="h-[380px]">
        <DiffEditor
          height="100%"
          language="python"
          theme="vs-dark"
          original={patch.original_code || ''}
          modified={patch.modified_code || ''}
          options={{
            readOnly: true,
            renderSideBySide: true,
            minimap: { enabled: false },
            fontSize: 13,
          }}
        />
      </div>
    </div>
  )
}
