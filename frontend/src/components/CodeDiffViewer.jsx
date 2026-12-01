import { useState } from 'react'
import { DiffEditor } from '@monaco-editor/react'
import { Check, X, FileCode2 } from 'lucide-react'

export default function CodeDiffViewer({ patches = [], onApprove, onReject }) {
  const [selectedIdx, setSelectedIdx] = useState(0)

  if (!patches.length) {
    return (
      <div className="bg-surface-900 border border-surface-700 rounded-xl p-6 text-sm text-ivory-400">
        No code patches generated.
      </div>
    )
  }

  const patch = patches[selectedIdx] || patches[0]

  return (
    <div className="bg-surface-900 border border-surface-700 rounded-xl overflow-hidden">
      <div className="border-b border-surface-700 px-4 py-3 flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2 overflow-x-auto">
          {patches.map((p, idx) => (
            <button
              key={p.id}
              type="button"
              onClick={() => setSelectedIdx(idx)}
              className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-mono border transition ${
                idx === selectedIdx
                  ? 'bg-sage-500/15 border-sage-500/30 text-sage-300'
                  : 'bg-surface-800 border-surface-700 text-ivory-300'
              }`}
            >
              <FileCode2 className="w-3.5 h-3.5" />
              {p.file_path}
              <span
                className={`ml-1 px-1.5 py-0.5 rounded text-[10px] ${
                  p.status === 'approved'
                    ? 'bg-sage-500/20 text-sage-300'
                    : p.status === 'rejected'
                    ? 'bg-coral-500/20 text-coral-300'
                    : 'bg-surface-700 text-ivory-300'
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
                className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-terracotta-600 hover:bg-terracotta-500 text-ivory-100 text-xs font-medium"
              >
                <Check className="w-3.5 h-3.5" /> Approve
              </button>
            )}
            {onReject && (
              <button
                type="button"
                onClick={() => onReject(patch.id)}
                className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-coral-600/85 hover:bg-coral-500 text-ivory-100 text-xs font-medium"
              >
                <X className="w-3.5 h-3.5" /> Reject
              </button>
            )}
          </div>
        )}
      </div>

      <div className="p-4 bg-surface-950 border-b border-surface-700 space-y-1.5 text-xs">
        <div>
          <span className="text-ivory-400 font-medium">Explanation: </span>
          <span className="text-ivory-200">{patch.explanation}</span>
        </div>
        <div>
          <span className="text-ivory-400 font-medium">Changelog Evidence: </span>
          <span className="text-sage-400">{patch.evidence}</span>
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
