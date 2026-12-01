import { useEffect, useState } from 'react'
import Header from '../components/Header'
import DependencyGraph from '../components/DependencyGraph'
import { listRepositories, scanRepository } from '../services/api'

export default function DependencyImpact() {
  const [repos, setRepos] = useState([])
  const [selectedId, setSelectedId] = useState('')
  const [graph, setGraph] = useState(null)

  useEffect(() => {
    listRepositories().then((res) => {
      setRepos(res.data || [])
      if (res.data?.[0]) setSelectedId(res.data[0].repository_id)
    })
  }, [])

  useEffect(() => {
    if (!selectedId) return
    scanRepository({ repository_id: selectedId }).then((res) => setGraph(res.data.dependency_graph))
  }, [selectedId])

  return (
    <div className="flex-1 flex flex-col">
      <Header
        title="Dependency Impact Intelligence"
        subtitle="Static Python import relationships, affected modules, and impact rating"
      />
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

        <DependencyGraph graph={graph} />
      </main>
    </div>
  )
}
