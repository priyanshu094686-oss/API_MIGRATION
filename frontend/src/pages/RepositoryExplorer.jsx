import { useEffect, useState } from 'react'
import { FolderTree, FileCode2, FileText } from 'lucide-react'
import Header from '../components/Header'
import { listRepositories, getRepositoryDetails, readRepositoryFile, scanRepository } from '../services/api'

export default function RepositoryExplorer() {
  const [repos, setRepos] = useState([])
  const [selectedId, setSelectedId] = useState('')
  const [details, setDetails] = useState(null)
  const [scan, setScan] = useState(null)
  const [selectedFile, setSelectedFile] = useState(null)

  useEffect(() => {
    listRepositories().then((res) => {
      setRepos(res.data || [])
      if (res.data?.[0]) setSelectedId(res.data[0].repository_id)
    })
  }, [])

  useEffect(() => {
    if (!selectedId) return
    getRepositoryDetails(selectedId).then((res) => setDetails(res.data))
    scanRepository({ repository_id: selectedId }).then((res) => setScan(res.data))
  }, [selectedId])

  const openFile = async (path) => {
    const { data } = await readRepositoryFile(selectedId, path)
    setSelectedFile(data)
  }

  return (
    <div className="flex-1 flex flex-col">
      <Header title="Repository Explorer" subtitle="Inspect ingested project structure, Python modules, and imports" />
      <main className="p-6 space-y-5">
        <div className="flex items-center gap-3">
          <label className="text-xs text-ivory-400">Repository:</label>
          <select
            value={selectedId}
            onChange={(e) => setSelectedId(e.target.value)}
            className="px-3 py-2 rounded-lg bg-surface-900 border border-surface-700 text-sm text-ivory-100"
          >
            {repos.map((r) => (
              <option key={r.repository_id} value={r.repository_id}>
                {r.name} ({r.source_type})
              </option>
            ))}
          </select>
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
          <div className="bg-surface-900 border border-surface-700 rounded-xl p-4 space-y-2 max-h-[560px] overflow-y-auto">
            <div className="text-xs font-semibold text-ivory-300 flex items-center gap-2 mb-2">
              <FolderTree className="w-4 h-4 text-sage-400" /> Files ({details?.file_count || 0})
            </div>
            {(details?.tree || []).map((f) => (
              <button
                key={f.path}
                type="button"
                onClick={() => openFile(f.path)}
                className="w-full text-left px-2.5 py-1.5 rounded hover:bg-surface-800 text-xs font-mono flex items-center gap-2 text-ivory-300"
              >
                {f.is_python ? (
                  <FileCode2 className="w-3.5 h-3.5 text-sage-400 shrink-0" />
                ) : (
                  <FileText className="w-3.5 h-3.5 text-ivory-500 shrink-0" />
                )}
                <span className="truncate">{f.path}</span>
              </button>
            ))}
          </div>

          <div className="lg:col-span-2 space-y-4">
            <div className="bg-surface-900 border border-surface-700 rounded-xl p-4">
              <div className="text-xs font-semibold text-ivory-300 mb-2">
                {selectedFile ? selectedFile.path : 'Select a file to inspect source'}
              </div>
              <pre className="p-3 rounded-lg bg-surface-950 border border-surface-700 text-xs font-mono text-ivory-200 overflow-x-auto max-h-80">
                {selectedFile?.content || 'Click any file on the left to view its contents.'}
              </pre>
            </div>

            {scan && (
              <div className="bg-surface-900 border border-surface-700 rounded-xl p-4">
                <div className="text-xs font-semibold text-ivory-300 mb-2">Detected Imports per Module</div>
                <div className="space-y-1.5 max-h-48 overflow-y-auto text-xs">
                  {Object.entries(scan.imports_map || {}).map(([fp, imps]) => (
                    <div key={fp} className="p-2 rounded bg-surface-950 border border-surface-700">
                      <span className="font-mono text-sage-400">{fp}:</span>{' '}
                      <span className="text-ivory-400">{imps.join(', ') || 'none'}</span>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        </div>
      </main>
    </div>
  )
}
