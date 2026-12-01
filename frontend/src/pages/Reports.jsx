import { useEffect, useState } from 'react'
import Header from '../components/Header'
import ReportViewer from '../components/ReportViewer'
import { listReports, getReport } from '../services/api'

export default function Reports() {
  const [reports, setReports] = useState([])
  const [activeReport, setActiveReport] = useState(null)

  useEffect(() => {
    listReports().then((res) => {
      const list = res.data || []
      setReports(list)
      if (list[0]) {
        getReport(list[0].report_id).then((r) => setActiveReport(r.data))
      }
    })
  }, [])

  const selectReport = async (id) => {
    const { data } = await getReport(id)
    setActiveReport(data)
  }

  return (
    <div className="flex-1 flex flex-col">
      <Header title="Migration Reports" subtitle="Downloadable Markdown and PDF audit reports" />
      <main className="p-6 space-y-5">
        <div className="grid grid-cols-1 lg:grid-cols-4 gap-5">
          <div className="bg-surface-900 border border-surface-700 rounded-xl p-4 space-y-2">
            <div className="text-xs font-semibold text-ivory-300 mb-2">Generated Reports</div>
            {reports.length === 0 ? (
              <div className="text-xs text-ivory-500">No reports generated yet.</div>
            ) : (
              reports.map((r) => (
                <button
                  key={r.report_id}
                  type="button"
                  onClick={() => selectReport(r.report_id)}
                  className={`w-full text-left p-3 rounded-lg border text-xs space-y-1 ${
                    activeReport?.report_id === r.report_id
                      ? 'bg-sage-500/10 border-sage-500/30 text-sage-300'
                      : 'bg-surface-950 border-surface-700 text-ivory-300'
                  }`}
                >
                  <div className="font-medium">{r.repository_name}</div>
                  <div className="text-ivory-400 font-mono">{r.library}</div>
                </button>
              ))
            )}
          </div>

          <div className="lg:col-span-3">
            {activeReport ? (
              <ReportViewer report={activeReport} />
            ) : (
              <div className="bg-surface-900 border border-surface-700 rounded-xl p-6 text-sm text-ivory-500">
                Select a report to preview or download.
              </div>
            )}
          </div>
        </div>
      </main>
    </div>
  )
}
