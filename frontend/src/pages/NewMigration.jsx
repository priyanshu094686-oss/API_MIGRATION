import { useEffect, useState } from 'react'
import { Play, ArrowRight, RotateCcw, CheckCircle2, Loader2, FileBarChart2 } from 'lucide-react'
import Header from '../components/Header'
import FileUpload from '../components/FileUpload'
import ChangelogInput from '../components/ChangelogInput'
import AIProviderSelector from '../components/AIProviderSelector'
import MigrationProgress from '../components/MigrationProgress'
import DependencyGraph from '../components/DependencyGraph'
import CodeDiffViewer from '../components/CodeDiffViewer'
import TestResults from '../components/TestResults'
import ConfidenceScore from '../components/ConfidenceScore'
import ReportViewer from '../components/ReportViewer'
import {
  scanRepository,
  generateMigrationPlan,
  startMigration,
  getMigrationStatus,
  approveMigrationPatches,
  rollbackMigration,
  getReport,
  getWsBaseUrl,
} from '../services/api'

export default function NewMigration() {
  const [step, setStep] = useState(1)
  const [repo, setRepo] = useState(null)
  const [changelog, setChangelog] = useState(null)
  const [provider, setProvider] = useState('deterministic')
  const [model, setModel] = useState('')
  const [scanResult, setScanResult] = useState(null)
  const [planResult, setPlanResult] = useState(null)
  const [migrationId, setMigrationId] = useState(null)
  const [migrationState, setMigrationState] = useState(null)
  const [report, setReport] = useState(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  // Poll + WebSocket for live migration progress
  useEffect(() => {
    if (!migrationId) return
    let active = true
    let ws = null

    try {
      ws = new WebSocket(`${getWsBaseUrl()}/ws/migration/${migrationId}`)
      ws.onmessage = () => {
        getMigrationStatus(migrationId).then((res) => {
          if (active) setMigrationState(res.data)
        })
      }
    } catch {
      // Fallback to polling
    }

    const timer = setInterval(async () => {
      try {
        const { data } = await getMigrationStatus(migrationId)
        if (!active) return
        setMigrationState(data)
        if (['completed', 'completed_with_warnings', 'failed', 'rolled_back'].includes(data.status)) {
          clearInterval(timer)
          if (data.report_id) {
            const rep = await getReport(data.report_id)
            if (active) setReport(rep.data)
          }
          setStep(9)
        }
      } catch {
        // ignore transient poll errors
      }
    }, 1000)

    return () => {
      active = false
      clearInterval(timer)
      if (ws) ws.close()
    }
  }, [migrationId])

  const handleScan = async () => {
    setBusy(true)
    setError('')
    try {
      const { data } = await scanRepository({
        repository_id: repo.repository_id,
        changelog_id: changelog.changelog_id,
      })
      setScanResult(data)
      setStep(5)
    } catch (err) {
      setError(err.response?.data?.detail || 'AST scan failed.')
    } finally {
      setBusy(false)
    }
  }

  const handleGeneratePlan = async () => {
    setBusy(true)
    setError('')
    try {
      const { data } = await generateMigrationPlan({
        repository_id: repo.repository_id,
        changelog_id: changelog.changelog_id,
      })
      setPlanResult(data)
      setStep(6)
    } catch (err) {
      setError(err.response?.data?.detail || 'Failed to generate migration plan.')
    } finally {
      setBusy(false)
    }
  }

  const handleStartMigration = async () => {
    setBusy(true)
    setError('')
    try {
      const { data } = await startMigration({
        repository_id: repo.repository_id,
        changelog_id: changelog.changelog_id,
        provider,
        model: model || null,
        max_retries: 3,
        run_tests: true,
      })
      setMigrationId(data.migration_id)
      setStep(7)
    } catch (err) {
      setError(err.response?.data?.detail || 'Failed to start migration.')
    } finally {
      setBusy(false)
    }
  }

  const handleApprovePatch = async (patchId) => {
    try {
      const { data } = await approveMigrationPatches(migrationId, {
        approved_patch_ids: [patchId],
        apply_to_workspace: true,
      })
      setMigrationState((prev) => ({ ...prev, patches: data.patches, approved: data.approved }))
    } catch (err) {
      setError(err.response?.data?.detail || 'Failed to approve patch.')
    }
  }

  const handleRejectPatch = async (patchId) => {
    try {
      const { data } = await approveMigrationPatches(migrationId, {
        rejected_patch_ids: [patchId],
        apply_to_workspace: true,
      })
      setMigrationState((prev) => ({ ...prev, patches: data.patches, approved: data.approved }))
    } catch (err) {
      setError(err.response?.data?.detail || 'Failed to reject patch.')
    }
  }

  const handleRollback = async () => {
    try {
      const { data } = await rollbackMigration(migrationId)
      setMigrationState((prev) => ({ ...prev, status: data.status, rolled_back: true }))
    } catch (err) {
      setError(err.response?.data?.detail || 'Rollback failed.')
    }
  }

  const stepLabels = [
    '1. Upload Repo',
    '2. Changelog',
    '3. AI Provider',
    '4. AST Scan',
    '5. Detected APIs',
    '6. Migration Plan',
    '7-8. Patch & Test',
    '9. Review Results',
    '10. Report',
  ]

  return (
    <div className="flex-1 flex flex-col">
      <Header
        title="New Self-Healing Migration"
        subtitle="Guided 10-step workflow: Read → Detect → Plan → Patch → Test → Self-Correct → Report"
      />

      <main className="p-6 space-y-6">
        {/* Step Indicator */}
        <div className="flex flex-wrap gap-2">
          {stepLabels.map((lbl, idx) => {
            const num = idx + 1
            const active = step === num || (step === 8 && num === 7)
            return (
              <button
                key={lbl}
                type="button"
                onClick={() => num <= step && setStep(num)}
                className={`px-3 py-1.5 rounded-lg text-xs font-medium border transition ${
                  active
                    ? 'bg-sage-500/15 border-terracotta-500/40 text-sage-300'
                    : num < step
                    ? 'bg-surface-900 border-surface-700 text-ivory-300'
                    : 'bg-surface-950 border-surface-700/80 text-ivory-500'
                }`}
              >
                {lbl}
              </button>
            )
          })}
        </div>

        {error && (
          <div className="p-3 rounded-lg bg-coral-500/10 border border-coral-500/30 text-xs text-coral-300">
            {error}
          </div>
        )}

        {/* STEP 1 */}
        {step === 1 && (
          <div className="space-y-4">
            <FileUpload
              onRepositoryLoaded={(data) => {
                setRepo(data)
                setStep(2)
              }}
            />
          </div>
        )}

        {/* STEP 2 */}
        {step === 2 && repo && (
          <div className="space-y-4">
            <div className="p-3 rounded-lg bg-sage-500/10 border border-sage-500/30 text-xs text-sage-300">
              Loaded repository <strong>{repo.name}</strong> ({repo.python_file_count} Python files, {repo.file_count} total files)
            </div>
            <ChangelogInput
              initialText={repo.demo_changelog || ''}
              provider={provider}
              onAnalysed={(cl) => {
                setChangelog(cl)
                setStep(3)
              }}
            />
          </div>
        )}

        {/* STEP 3 */}
        {step === 3 && changelog && (
          <div className="space-y-4">
            <div className="p-3 rounded-lg bg-surface-900 border border-surface-700 text-xs text-ivory-300">
              Parsed <strong>{changelog.changes?.length || 0}</strong> breaking change(s) for{' '}
              <code className="text-sage-400">{changelog.library}</code>
            </div>
            <AIProviderSelector
              selectedProvider={provider}
              onSelect={(id, mdl) => {
                setProvider(id)
                setModel(mdl || '')
              }}
            />
            <button
              type="button"
              onClick={() => setStep(4)}
              className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-terracotta-600 hover:bg-terracotta-500 text-ivory-100 text-sm font-medium"
            >
              Continue to AST Analysis <ArrowRight className="w-4 h-4" />
            </button>
          </div>
        )}

        {/* STEP 4 */}
        {step === 4 && (
          <div className="bg-surface-900 border border-surface-700 rounded-xl p-6 space-y-4">
            <h2 className="text-sm font-semibold text-ivory-100">Ready to Analyse Repository AST</h2>
            <p className="text-xs text-ivory-400">
              MigrationIQ will scan all Python files using Python&apos;s AST module (without executing untrusted code) and build a static import dependency graph.
            </p>
            <button
              type="button"
              disabled={busy}
              onClick={handleScan}
              className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-terracotta-600 hover:bg-terracotta-500 text-ivory-100 text-sm font-medium"
            >
              {busy ? <Loader2 className="w-4 h-4 animate-spin" /> : <Play className="w-4 h-4" />}
              Run AST & Dependency Scan
            </button>
          </div>
        )}

        {/* STEP 5 */}
        {step === 5 && scanResult && (
          <div className="space-y-4">
            <div className="bg-surface-900 border border-surface-700 rounded-xl p-5 space-y-3">
              <div className="flex items-center justify-between">
                <h2 className="text-sm font-semibold text-ivory-100">
                  Detected Deprecated APIs ({scanResult.detected_calls.length})
                </h2>
                <button
                  type="button"
                  disabled={busy}
                  onClick={handleGeneratePlan}
                  className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-terracotta-600 hover:bg-terracotta-500 text-ivory-100 text-xs font-medium"
                >
                  {busy ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <ArrowRight className="w-3.5 h-3.5" />}
                  Generate Migration Plan
                </button>
              </div>

              <div className="space-y-2">
                {scanResult.detected_calls.map((c) => (
                  <div key={c.id} className="p-3 rounded-lg bg-surface-950 border border-surface-700 text-xs space-y-1">
                    <div className="flex items-center justify-between">
                      <span className="font-mono text-sage-400">
                        {c.file_path}:{c.line_number}
                      </span>
                      <span className="text-ivory-400">{c.call_type}</span>
                    </div>
                    <div className="text-ivory-200">
                      <code>{c.old_api}</code> → <code className="text-sage-400">{c.suggested_new_api || 'MANUAL REVIEW'}</code>
                    </div>
                    <pre className="text-[11px] text-ivory-400 font-mono bg-surface-900 p-2 rounded">
                      {c.code_snippet}
                    </pre>
                  </div>
                ))}
              </div>
            </div>

            <DependencyGraph graph={scanResult.dependency_graph} />
          </div>
        )}

        {/* STEP 6 */}
        {step === 6 && planResult && (
          <div className="bg-surface-900 border border-surface-700 rounded-xl p-5 space-y-4">
            <div className="flex items-center justify-between">
              <div>
                <h2 className="text-sm font-semibold text-ivory-100">Migration Plan</h2>
                <p className="text-xs text-ivory-400">
                  {planResult.summary?.auto_patchable || 0} auto-patchable • {planResult.summary?.needs_human_review || 0} needing human review
                </p>
              </div>
              <button
                type="button"
                disabled={busy}
                onClick={handleStartMigration}
                className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-terracotta-600 hover:bg-terracotta-500 text-ivory-100 text-sm font-medium"
              >
                {busy ? <Loader2 className="w-4 h-4 animate-spin" /> : <Play className="w-4 h-4" />}
                Execute Migration & Self-Healing Tests
              </button>
            </div>

            <div className="space-y-2">
              {planResult.plan_items.map((item) => (
                <div key={item.id} className="p-3 rounded-lg bg-surface-950 border border-surface-700 text-xs flex items-start justify-between gap-4">
                  <div className="space-y-1">
                    <div className="font-mono text-sage-400">
                      {item.file_path}:{item.line_number}
                    </div>
                    <div className="text-ivory-200">{item.reason}</div>
                    <div className="text-ivory-500">Evidence: {item.changelog_evidence}</div>
                  </div>
                  <div className="text-right shrink-0">
                    <span className="px-2 py-0.5 rounded bg-surface-800 text-ivory-300 font-medium">
                      {item.risk_rating}
                    </span>
                    <div className="text-[11px] text-ivory-400 mt-1">{item.confidence_score}%</div>
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* STEP 7-8 */}
        {(step === 7 || step === 8) && (
          <MigrationProgress
            currentStage={migrationState?.current_stage || 'queued'}
            progress={migrationState?.progress_percent || 0}
            status={migrationState?.status || 'running'}
            logs={migrationState?.logs || []}
          />
        )}

        {/* STEP 9 */}
        {step === 9 && migrationState && (
          <div className="space-y-6">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div className="flex items-center gap-2 text-sage-400 text-sm font-medium">
                <CheckCircle2 className="w-5 h-5" />
                Migration pipeline finished ({migrationState.status})
              </div>
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  onClick={handleRollback}
                  className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg bg-coral-500/15 hover:bg-coral-500/25 border border-coral-500/30 text-xs text-coral-300"
                >
                  <RotateCcw className="w-3.5 h-3.5" /> Rollback Workspace
                </button>
                {report && (
                  <button
                    type="button"
                    onClick={() => setStep(10)}
                    className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg bg-terracotta-600 hover:bg-terracotta-500 text-xs text-ivory-100 font-medium"
                  >
                    <FileBarChart2 className="w-3.5 h-3.5" /> View & Download Report
                  </button>
                )}
              </div>
            </div>

            <ConfidenceScore
              score={migrationState.confidence_score}
              label={migrationState.confidence_label}
              breakdown={migrationState.confidence_breakdown}
            />

            <TestResults
              baselineTests={migrationState.baseline_tests}
              finalTests={migrationState.final_tests}
              correctionAttempts={migrationState.correction_attempts}
              regressionReport={migrationState.regression_report}
            />

            <CodeDiffViewer
              patches={migrationState.patches}
              onApprove={handleApprovePatch}
              onReject={handleRejectPatch}
            />
          </div>
        )}

        {/* STEP 10 */}
        {step === 10 && report && <ReportViewer report={report} />}
      </main>
    </div>
  )
}
