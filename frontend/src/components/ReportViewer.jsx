import { Download, FileText } from 'lucide-react'
import { getReportDownloadUrl } from '../services/api'

export default function ReportViewer({ report }) {
  if (!report) return null

  return (
    <div className="bg-surface-900 border border-surface-700 rounded-xl overflow-hidden">
      <div className="px-5 py-3.5 border-b border-surface-700 flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2">
          <FileText className="w-4 h-4 text-sage-400" />
          <span className="text-sm font-semibold text-ivory-100">
            Migration Report — {report.repository_name}
          </span>
        </div>
        <div className="flex items-center gap-2">
          <a
            href={getReportDownloadUrl(report.report_id, 'md')}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-surface-800 hover:bg-surface-700 border border-surface-700 text-xs text-ivory-200"
          >
            <Download className="w-3.5 h-3.5" /> Markdown (.md)
          </a>
          <a
            href={getReportDownloadUrl(report.report_id, 'pdf')}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-terracotta-600 hover:bg-terracotta-500 text-xs text-ivory-100 font-medium"
          >
            <Download className="w-3.5 h-3.5" /> PDF (.pdf)
          </a>
        </div>
      </div>

      <pre className="p-5 text-xs font-mono text-ivory-300 bg-surface-950 overflow-x-auto max-h-[520px] whitespace-pre-wrap">
        {report.markdown_content}
      </pre>
    </div>
  )
}
