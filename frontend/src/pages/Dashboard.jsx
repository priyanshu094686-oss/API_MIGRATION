import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import {
  Activity,
  CheckCircle2,
  XCircle,
  AlertTriangle,
  FileCode2,
  ShieldCheck,
  Wand2,
  Cpu,
} from 'lucide-react'
import { ResponsiveContainer, BarChart, Bar, XAxis, YAxis, Tooltip } from 'recharts'
import Header from '../components/Header'
import StatCard from '../components/StatCard'
import { getDashboardStats } from '../services/api'

export default function Dashboard() {
  const [stats, setStats] = useState(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    getDashboardStats()
      .then((res) => setStats(res.data))
      .catch(() => {})
      .finally(() => setLoading(false))
  }, [])

  const chartData = (stats?.recent_migrations || [])
    .slice(0, 6)
    .reverse()
    .map((m) => ({
      name: m.repository_name?.slice(0, 12) || m.migration_id,
      confidence: m.confidence_score || 0,
      deprecated: m.deprecated_calls_detected || 0,
    }))

  return (
    <div className="flex-1 flex flex-col">
      <Header
        title="Dashboard"
        subtitle="Real-time telemetry from SQLite migration memory and AI providers"
      />

      <main className="p-6 space-y-6">
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-6 gap-4">
          <StatCard
            title="Total Migrations"
            value={loading ? '...' : stats?.total_migrations ?? 0}
            icon={Activity}
            accent="blue"
          />
          <StatCard
            title="Successful"
            value={loading ? '...' : stats?.successful_migrations ?? 0}
            icon={CheckCircle2}
            accent="emerald"
          />
          <StatCard
            title="Failed / Warnings"
            value={loading ? '...' : stats?.failed_migrations ?? 0}
            icon={XCircle}
            accent="rose"
          />
          <StatCard
            title="Deprecated Calls"
            value={loading ? '...' : stats?.deprecated_calls_detected ?? 0}
            icon={AlertTriangle}
            accent="amber"
          />
          <StatCard
            title="Files Analysed"
            value={loading ? '...' : stats?.files_analysed ?? 0}
            icon={FileCode2}
            accent="blue"
          />
          <StatCard
            title="Avg Confidence"
            value={loading ? '...' : `${stats?.average_confidence ?? 0}%`}
            icon={ShieldCheck}
            accent="emerald"
          />
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          <div className="lg:col-span-2 bg-surface-900 border border-surface-700 rounded-xl p-5">
            <div className="flex items-center justify-between mb-4">
              <h2 className="text-sm font-semibold text-ivory-100">
                Confidence & Deprecated Calls (Recent Migrations)
              </h2>
              <Link
                to="/migrate"
                className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-terracotta-600 hover:bg-terracotta-500 text-xs font-medium text-ivory-100"
              >
                <Wand2 className="w-3.5 h-3.5" /> New Migration
              </Link>
            </div>
            {chartData.length === 0 ? (
              <div className="h-56 flex items-center justify-center text-sm text-ivory-500">
                No migrations recorded yet. Start a migration or run the demo project.
              </div>
            ) : (
              <div className="h-56">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={chartData}>
                    <XAxis dataKey="name" stroke="#a4968b" fontSize={11} />
                    <YAxis stroke="#a4968b" fontSize={11} />
                    <Tooltip
                      contentStyle={{
                        backgroundColor: '#1e181d',
                        borderColor: '#392e37',
                        fontSize: '12px',
                      }}
                    />
                    <Bar dataKey="confidence" name="Confidence %" fill="#52b788" radius={[4, 4, 0, 0]} />
                    <Bar dataKey="deprecated" name="Deprecated APIs" fill="#e07a5f" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            )}
          </div>

          <div className="bg-surface-900 border border-surface-700 rounded-xl p-5 space-y-3">
            <h2 className="text-sm font-semibold text-ivory-100 flex items-center gap-2">
              <Cpu className="w-4 h-4 text-sage-400" /> AI Provider Status
            </h2>
            <div className="space-y-2.5">
              {(stats?.providers || []).map((p) => (
                <div
                  key={p.id}
                  className="p-3 rounded-lg bg-surface-950 border border-surface-700 flex items-center justify-between"
                >
                  <div>
                    <div className="text-xs font-medium text-ivory-200">{p.name}</div>
                    <div className="text-[11px] text-ivory-500 font-mono">{p.model}</div>
                  </div>
                  <span
                    className={`px-2 py-0.5 rounded text-[11px] font-medium ${
                      p.connected || p.id === 'deterministic'
                        ? 'bg-sage-500/15 text-sage-400'
                        : p.configured
                        ? 'bg-ochre-500/15 text-ochre-400'
                        : 'bg-surface-800 text-ivory-400'
                    }`}
                  >
                    {p.connected || p.id === 'deterministic'
                      ? 'Ready'
                      : p.configured
                      ? 'Configured'
                      : 'Not Set'}
                  </span>
                </div>
              ))}
            </div>
          </div>
        </div>

        <div className="bg-surface-900 border border-surface-700 rounded-xl p-5">
          <h2 className="text-sm font-semibold text-ivory-100 mb-3">Recent Migration Activities</h2>
          {(stats?.recent_migrations || []).length === 0 ? (
            <div className="text-sm text-ivory-500 py-4">No migration history yet.</div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="text-ivory-400 border-b border-surface-700">
                  <tr>
                    <th className="py-2.5 pr-4">Repository</th>
                    <th className="py-2.5 pr-4">Library</th>
                    <th className="py-2.5 pr-4">Status</th>
                    <th className="py-2.5 pr-4">Regression</th>
                    <th className="py-2.5 pr-4">Confidence</th>
                    <th className="py-2.5">Provider</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-surface-700/60">
                  {stats.recent_migrations.map((m) => (
                    <tr key={m.migration_id} className="text-ivory-300">
                      <td className="py-2.5 pr-4 font-medium">{m.repository_name}</td>
                      <td className="py-2.5 pr-4 font-mono text-sage-400">{m.library}</td>
                      <td className="py-2.5 pr-4">{m.status}</td>
                      <td className="py-2.5 pr-4">{m.regression_status}</td>
                      <td className="py-2.5 pr-4 font-semibold">{m.confidence_score}/100</td>
                      <td className="py-2.5 font-mono">{m.provider_used}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      </main>
    </div>
  )
}
