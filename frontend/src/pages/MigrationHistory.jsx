import { useEffect, useState } from 'react'
import { Search } from 'lucide-react'
import Header from '../components/Header'
import CodeDiffViewer from '../components/CodeDiffViewer'
import TestResults from '../components/TestResults'
import { listMigrations } from '../services/api'

export default function MigrationHistory() {
  const [items, setItems] = useState([])
  const [search, setSearch] = useState('')
  const [selected, setSelected] = useState(null)

  const load = (q = '') => {
    listMigrations(q).then((res) => {
      setItems(res.data || [])
      if (res.data?.[0] && !selected) setSelected(res.data[0])
    })
  }

  useEffect(() => {
    load()
  }, [])

  return (
    <div className="flex-1 flex flex-col">
      <Header
        title="Migration History"
        subtitle="Searchable SQLite migration memory: patches, test outcomes, and self-corrections"
      />
      <main className="p-6 space-y-5">
        <div className="flex items-center gap-2 max-w-md">
          <div className="relative flex-1">
            <Search className="w-4 h-4 text-ivory-500 absolute left-3 top-2.5" />
            <input
              type="text"
              placeholder="Search repository, library, or status..."
              value={search}
              onChange={(e) => {
                setSearch(e.target.value)
                load(e.target.value)
              }}
              className="w-full pl-9 pr-3 py-2 rounded-lg bg-surface-900 border border-surface-700 text-sm text-ivory-100"
            />
          </div>
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
          <div className="bg-surface-900 border border-surface-700 rounded-xl p-4 space-y-2 max-h-[600px] overflow-y-auto">
            {items.length === 0 ? (
              <div className="text-xs text-ivory-500 p-2">No migrations found.</div>
            ) : (
              items.map((m) => (
                <button
                  key={m.migration_id}
                  type="button"
                  onClick={() => setSelected(m)}
                  className={`w-full text-left p-3 rounded-lg border text-xs space-y-1 transition ${
                    selected?.migration_id === m.migration_id
                      ? 'bg-sage-500/10 border-sage-500/30'
                      : 'bg-surface-950 border-surface-700 hover:border-surface-700'
                  }`}
                >
                  <div className="flex items-center justify-between font-medium text-ivory-100">
                    <span>{m.repository_name}</span>
                    <span className="text-sage-400">{m.confidence_score}/100</span>
                  </div>
                  <div className="text-ivory-400 font-mono">{m.library}</div>
                  <div className="text-ivory-500">
                    {m.status} • {m.regression_status}
                  </div>
                </button>
              ))
            )}
          </div>

          <div className="lg:col-span-2 space-y-5">
            {selected ? (
              <>
                <TestResults
                  baselineTests={selected.baseline_tests}
                  finalTests={selected.final_tests}
                  correctionAttempts={selected.correction_attempts}
                  regressionReport={selected.regression_report}
                />
                <CodeDiffViewer patches={selected.patches} />
              </>
            ) : (
              <div className="bg-surface-900 border border-surface-700 rounded-xl p-6 text-sm text-ivory-500">
                Select a migration from the list to inspect diffs and test results.
              </div>
            )}
          </div>
        </div>
      </main>
    </div>
  )
}
