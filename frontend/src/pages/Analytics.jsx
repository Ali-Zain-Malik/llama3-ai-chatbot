import { useCallback, useEffect, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import factoryMod from 'react-plotly.js/factory'
import plotlyMod from 'plotly.js-dist-min'
import {
  ArrowLeftIcon,
  ArrowPathIcon,
  ChartBarIcon,
  CheckCircleIcon,
  ClockIcon,
  StarIcon,
  SparklesIcon,
  TableCellsIcon,
  Squares2X2Icon,
  InformationCircleIcon,
  CalendarIcon,
  TagIcon,
  XMarkIcon,
} from '@heroicons/react/24/outline'
import toast from 'react-hot-toast'
import { api } from '../api/client'
import { cn } from '../lib/cn'

// Defensive unwrap for Plotly CJS / Vite interop
const createPlotlyComponent = factoryMod?.default ?? factoryMod
const Plotly = plotlyMod?.default ?? plotlyMod
const Plot = createPlotlyComponent(Plotly)

function ChartCard({ title, fig, loading, error, subtitle }) {
  return (
    <section className="rounded-2xl bg-zinc-900/70 border border-white/5 p-4 sm:p-5 flex flex-col shadow-lg backdrop-blur">
      <div className="mb-2">
        <h3 className="text-sm font-semibold text-zinc-200">{title}</h3>
        {subtitle && <p className="text-xs text-zinc-500 mt-0.5">{subtitle}</p>}
      </div>
      <div className="flex-1 min-h-[340px] flex items-center justify-center">
        {loading ? (
          <div className="flex items-center gap-2 text-sm text-zinc-500 animate-pulse">
            <ArrowPathIcon className="w-4 h-4 animate-spin" />
            Loading chart…
          </div>
        ) : error ? (
          <div className="flex flex-col items-center justify-center gap-1.5 text-sm">
            <div className="text-red-400">Failed to render figure</div>
            <div className="text-xs text-zinc-500">{error}</div>
          </div>
        ) : fig ? (
          <Plot
            data={fig.data}
            layout={{ ...fig.layout, autosize: true, height: 340 }}
            config={{ responsive: true, displaylogo: false, displayModeBar: false }}
            useResizeHandler
            style={{ width: '100%', height: '340px' }}
          />
        ) : (
          <div className="text-xs text-zinc-500">No chart data available</div>
        )}
      </div>
    </section>
  )
}

function KpiCard({ title, value, subtitle, icon: Icon, colorClass, highlight }) {
  return (
    <div className="rounded-2xl bg-zinc-900/80 border border-white/5 p-4 sm:p-5 flex flex-col justify-between shadow-lg relative overflow-hidden">
      <div className="flex items-start justify-between gap-3">
        <div>
          <span className="text-xs font-medium text-zinc-400">{title}</span>
          <div className="text-2xl sm:text-3xl font-bold tracking-tight text-zinc-100 mt-1">
            {value}
          </div>
        </div>
        <div className={cn('p-2.5 rounded-xl bg-white/5 ring-1 ring-white/10 shrink-0', colorClass)}>
          <Icon className="w-5 h-5" />
        </div>
      </div>
      {subtitle && (
        <div className="text-[11px] text-zinc-500 mt-2.5 flex items-center gap-1.5">
          {highlight && <span className="w-1.5 h-1.5 rounded-full bg-brand-400 shrink-0"></span>}
          <span>{subtitle}</span>
        </div>
      )}
    </div>
  )
}

function SessionInsightsCard({ session, kpis, onClear }) {
  if (!session) return null
  const isTerminated = session.status === 'terminated'
  const createdDate = session.created_at
    ? new Date(session.created_at).toLocaleString(undefined, {
        dateStyle: 'medium',
        timeStyle: 'short',
      })
    : 'Recently'

  return (
    <div className="rounded-2xl bg-zinc-900/90 border border-white/10 p-4 sm:p-6 shadow-xl backdrop-blur relative overflow-hidden">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-b border-white/5 pb-4">
        <div className="flex items-start gap-3">
          <div className="p-2.5 rounded-xl bg-brand-500/10 text-brand-300 ring-1 ring-brand-400/20 shrink-0 mt-0.5">
            <InformationCircleIcon className="w-5 h-5" />
          </div>
          <div>
            <div className="flex items-center gap-2">
              <span className="text-xs uppercase tracking-wider font-semibold text-zinc-400">
                Session-Level Insights (FR21)
              </span>
              <span
                className={cn(
                  'text-[10px] font-medium px-2 py-0.5 rounded-full ring-1',
                  isTerminated
                    ? 'bg-amber-500/15 text-amber-300 ring-amber-400/30'
                    : 'bg-emerald-500/15 text-emerald-300 ring-emerald-400/30',
                )}
              >
                {isTerminated ? 'Archived (Terminated)' : 'Active (In Progress)'}
              </span>
            </div>
            <h2 className="text-base sm:text-lg font-semibold text-zinc-100 mt-1">
              {session.title || 'Conversation Session'}
            </h2>
          </div>
        </div>
        <button
          type="button"
          onClick={onClear}
          className="self-start sm:self-auto text-xs px-3 py-1.5 rounded-xl bg-zinc-800 text-zinc-300 hover:text-zinc-100 hover:bg-zinc-700 transition-colors inline-flex items-center gap-1.5 cursor-pointer shrink-0"
        >
          <span>View All Sessions</span>
          <XMarkIcon className="w-3.5 h-3.5" />
        </button>
      </div>

      <div className="grid grid-cols-2 sm:grid-cols-4 gap-4 pt-4 text-xs">
        <div>
          <span className="text-zinc-500 block">Created On</span>
          <span className="font-medium text-zinc-200 mt-0.5 inline-flex items-center gap-1">
            <CalendarIcon className="w-3.5 h-3.5 text-zinc-400" />
            {createdDate}
          </span>
        </div>
        <div>
          <span className="text-zinc-500 block">Domain / Primary Topic</span>
          <span className="font-medium text-brand-300 mt-0.5 inline-flex items-center gap-1">
            <TagIcon className="w-3.5 h-3.5" />
            {session.topic_label ? session.topic_label.replace(/\s*>\s*/g, ' › ') : 'Dynamic Classification'}
          </span>
        </div>
        <div>
          <span className="text-zinc-500 block">Session Turns</span>
          <span className="font-medium text-zinc-200 mt-0.5 block">
            {kpis.total_turns || 0} Turns Logged
          </span>
        </div>
        <div>
          <span className="text-zinc-500 block">Session Correctness</span>
          <span className="font-semibold text-emerald-400 mt-0.5 block">
            {kpis.overall_correctness_pct != null ? `${kpis.overall_correctness_pct}%` : '—'}
          </span>
        </div>
      </div>

      {isTerminated && (
        <div className="mt-4 pt-3 border-t border-white/5 text-[11px] text-amber-300/90 flex items-center gap-2">
          <span className="w-2 h-2 rounded-full bg-amber-400 shrink-0"></span>
          <span>
            This session is finalized. Full analytics metrics and topic distributions have been archived permanently to MongoDB (FR22).
          </span>
        </div>
      )}
    </div>
  )
}

export default function Analytics() {
  const [searchParams, setSearchParams] = useSearchParams()
  const currentSessionId = searchParams.get('session_id') || ''

  const [loading, setLoading] = useState(true)
  const [summaryData, setSummaryData] = useState(null)
  const [graphsData, setGraphsData] = useState(null)
  const [activeTab, setActiveTab] = useState('performance') // 'performance' | 'latency' | 'feedback' | 'all'
  const [showTables, setShowTables] = useState(true)

  const demoParam = searchParams.get('demo') === 'true'

  const loadData = useCallback(async (sid, demo) => {
    setLoading(true)
    try {
      const params = {}
      if (sid) params.session_id = sid
      if (demo) params.demo = true
      const [sumRes, graphsRes] = await Promise.all([
        api.get('/analytics/dashboard-summary', { params }),
        api.get('/analytics/graphs', { params }),
      ])
      setSummaryData(sumRes.data)
      setGraphsData(graphsRes.data)
    } catch (err) {
      toast.error(err.response?.data?.detail || 'Failed to fetch analytics')
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    // Fetch-on-parameter-change: showing the spinner before the request starts is intended here
    // eslint-disable-next-line react-hooks/set-state-in-effect
    loadData(currentSessionId, demoParam)
  }, [loadData, currentSessionId, demoParam])

  const handleSessionChange = (e) => {
    const val = e.target.value
    if (val) {
      setSearchParams({ session_id: val })
    } else {
      setSearchParams({})
    }
  }

  const kpis = summaryData?.kpis || {}
  const tables = summaryData?.tables || {}
  const graphs = graphsData?.graphs || {}
  const isBaseline = summaryData?.is_baseline ?? false
  const availableSessions = summaryData?.available_sessions || []
  const selectedSession = availableSessions.find((s) => s.id === currentSessionId)

  return (
    <div className="flex flex-col h-full bg-zinc-950 text-zinc-100 overflow-y-auto">
      {/* Top Header */}
      <header className="sticky top-0 z-20 flex items-center justify-between h-16 px-4 sm:px-8 bg-zinc-950/80 backdrop-blur-xl border-b border-white/5">
        <div className="flex items-center gap-3">
          <Link
            to="/"
            className="p-2 -ml-2 rounded-lg text-zinc-300 hover:bg-white/5 inline-flex items-center gap-1.5 transition-colors"
            aria-label="Back to chat"
          >
            <ArrowLeftIcon className="w-5 h-5" />
            <span className="text-sm hidden sm:inline">Back to Chat</span>
          </Link>
          <div className="h-4 w-px bg-white/10 hidden sm:block"></div>
          <div>
            <h1 className="text-base font-semibold text-zinc-100 flex items-center gap-2">
              <span>Analytics Dashboard</span>
              <span className="text-[10px] font-mono px-2 py-0.5 rounded-full bg-brand-500/15 text-brand-300 ring-1 ring-brand-400/30">
                FR14–FR22
              </span>
            </h1>
            <p className="text-[11px] text-zinc-500 hidden sm:block">
              Multi-Turn LLaMA 3 Chatbot Evaluation · Group S26PROJECT3A592
            </p>
          </div>
        </div>

        {/* Header Controls */}
        <div className="flex items-center gap-2 sm:gap-3">
          {/* Baseline Demo Badge */}
          {isBaseline && (
            <span
              className="inline-flex items-center gap-1.5 text-[11px] font-medium px-2.5 py-1 rounded-full bg-blue-500/10 text-blue-300 ring-1 ring-blue-400/30"
              title="Showing academic baseline demonstration data"
            >
              <SparklesIcon className="w-3.5 h-3.5 text-blue-400" />
              <span className="hidden md:inline">Benchmark Baseline Mode</span>
            </span>
          )}

          {/* Session Dropdown Filter */}
          <div className="relative">
            <select
              value={currentSessionId}
              onChange={handleSessionChange}
              className="text-xs bg-zinc-900 border border-white/10 rounded-xl px-3 py-1.5 text-zinc-200 focus:outline-none focus:ring-1 focus:ring-brand-500 cursor-pointer"
            >
              <option value="">All Sessions (Aggregate)</option>
              {availableSessions.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.title.length > 28 ? s.title.slice(0, 28) + '…' : s.title} {s.status === 'terminated' ? '(Archived)' : ''}
                </option>
              ))}
            </select>
          </div>

          <button
            type="button"
            onClick={() => loadData(currentSessionId, demoParam)}
            className="p-2 rounded-xl text-zinc-300 hover:bg-white/5 border border-white/5 hover:border-white/10 transition-colors cursor-pointer"
            title="Refresh analytics data"
          >
            <ArrowPathIcon className={cn('w-4 h-4', loading && 'animate-spin')} />
          </button>
        </div>
      </header>

      {/* Main Content Area */}
      <main className="flex-1 max-w-7xl w-full mx-auto px-4 sm:px-8 py-6 space-y-6">
        {/* Dedicated Session Insights Card when a session is selected (FR21) */}
        {selectedSession && (
          <SessionInsightsCard
            session={selectedSession}
            kpis={kpis}
            onClear={() => setSearchParams({})}
          />
        )}

        {/* KPI Cards Row (FR17 & FR18) */}
        <section className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          <KpiCard
            title="Overall Correctness"
            value={kpis.overall_correctness_pct != null ? `${kpis.overall_correctness_pct}%` : '—'}
            subtitle="Formula: (Correct + 0.5 × Partial) / Total"
            icon={CheckCircleIcon}
            colorClass="text-emerald-400"
            highlight
          />
          <KpiCard
            title="Dialogue Volume"
            value={kpis.total_turns != null ? `${kpis.total_turns} Turns` : '—'}
            subtitle={`Spanning ${kpis.total_sessions ?? 0} conversation sessions`}
            icon={ChartBarIcon}
            colorClass="text-brand-400"
          />
          <KpiCard
            title="Mean Response Latency"
            value={kpis.avg_response_time_ms != null ? `${kpis.avg_response_time_ms} ms` : '—'}
            subtitle="Average inference & streaming response time"
            icon={ClockIcon}
            colorClass="text-sky-400"
          />
          <KpiCard
            title="User Satisfaction Rating"
            value={kpis.avg_rating != null ? `${kpis.avg_rating} / 4.0` : '—'}
            subtitle="Calculated over 4-star user feedback system"
            icon={StarIcon}
            colorClass="text-amber-400"
          />
        </section>

        {/* Section Navigation Tabs & Table Toggle */}
        <section className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-3 border-b border-white/5 pb-3">
          <div className="flex items-center gap-1.5 overflow-x-auto no-scrollbar">
            <button
              type="button"
              onClick={() => setActiveTab('performance')}
              className={cn(
                'px-3 py-1.5 rounded-xl text-xs font-medium transition-all cursor-pointer',
                activeTab === 'performance'
                  ? 'bg-brand-500 text-white shadow-md shadow-brand-900/40'
                  : 'bg-zinc-900 text-zinc-400 hover:text-zinc-200 hover:bg-zinc-800',
              )}
            >
              Model Performance
            </button>
            <button
              type="button"
              onClick={() => setActiveTab('latency')}
              className={cn(
                'px-3 py-1.5 rounded-xl text-xs font-medium transition-all cursor-pointer',
                activeTab === 'latency'
                  ? 'bg-brand-500 text-white shadow-md shadow-brand-900/40'
                  : 'bg-zinc-900 text-zinc-400 hover:text-zinc-200 hover:bg-zinc-800',
              )}
            >
              Latency & Topics
            </button>
            <button
              type="button"
              onClick={() => setActiveTab('feedback')}
              className={cn(
                'px-3 py-1.5 rounded-xl text-xs font-medium transition-all cursor-pointer',
                activeTab === 'feedback'
                  ? 'bg-brand-500 text-white shadow-md shadow-brand-900/40'
                  : 'bg-zinc-900 text-zinc-400 hover:text-zinc-200 hover:bg-zinc-800',
              )}
            >
              User Feedback
            </button>
            <button
              type="button"
              onClick={() => setActiveTab('all')}
              className={cn(
                'px-3 py-1.5 rounded-xl text-xs font-medium transition-all cursor-pointer inline-flex items-center gap-1.5',
                activeTab === 'all'
                  ? 'bg-brand-500 text-white shadow-md shadow-brand-900/40'
                  : 'bg-zinc-900 text-zinc-400 hover:text-zinc-200 hover:bg-zinc-800',
              )}
            >
              <Squares2X2Icon className="w-3.5 h-3.5" />
              <span>All 7 Graphs</span>
            </button>
          </div>

          <button
            type="button"
            onClick={() => setShowTables(!showTables)}
            className={cn(
              'text-xs px-3 py-1.5 rounded-xl border transition-colors inline-flex items-center gap-1.5 cursor-pointer',
              showTables
                ? 'bg-zinc-800 text-zinc-200 border-white/10'
                : 'bg-zinc-900 text-zinc-400 border-white/5 hover:text-zinc-200',
            )}
          >
            <TableCellsIcon className="w-4 h-4" />
            <span>{showTables ? 'Hide Analytical Tables' : 'Show Analytical Tables'}</span>
          </button>
        </section>

        {/* Visual Graphs Grid (FR20: 7 Exact Figures) */}
        <section className="space-y-4">
          {activeTab === 'performance' && (
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
              <ChartCard
                title="Graph 2: Accuracy per Topic"
                subtitle="Calculated accuracy % across classified domain topics"
                fig={graphs.topic_accuracy}
                loading={loading}
              />
              <ChartCard
                title="Graph 3: Accuracy vs. Dialogue Phase"
                subtitle="Accuracy trajectory across Start, Middle, and End dialogue phases"
                fig={graphs.phase_accuracy}
                loading={loading}
              />
              <div className="lg:col-span-2">
                <ChartCard
                  title="Graph 4: Correctness Breakdown"
                  subtitle="Total counts of Correct, Partially Correct, and Incorrect responses"
                  fig={graphs.correctness_breakdown}
                  loading={loading}
                />
              </div>
            </div>
          )}

          {activeTab === 'latency' && (
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
              <ChartCard
                title="Graph 5: Response Time Trend"
                subtitle="Latency trajectory (ms) across sequential conversation turns"
                fig={graphs.response_time_trend}
                loading={loading}
              />
              <ChartCard
                title="Graph 1: Domain Topic Distribution"
                subtitle="Proportion of user queries classified by vector topic similarity"
                fig={graphs.topic_distribution}
                loading={loading}
              />
            </div>
          )}

          {activeTab === 'feedback' && (
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
              <ChartCard
                title="Graph 6: Star Rating Distribution"
                subtitle="Frequency count of 1 to 4 star user evaluations"
                fig={graphs.rating_distribution}
                loading={loading}
              />
              <ChartCard
                title="Graph 7: Response Length Preference"
                subtitle="User feedback preference: Short, To the Point, vs Lengthy"
                fig={graphs.length_preference}
                loading={loading}
              />
            </div>
          )}

          {activeTab === 'all' && (
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
              <ChartCard
                title="Graph 1: Domain Topic Distribution"
                subtitle="Pie Chart of classified domain topics"
                fig={graphs.topic_distribution}
                loading={loading}
              />
              <ChartCard
                title="Graph 2: Accuracy per Topic"
                subtitle="Bar Chart of accuracy % per domain"
                fig={graphs.topic_accuracy}
                loading={loading}
              />
              <ChartCard
                title="Graph 3: Accuracy vs. Dialogue Phase"
                subtitle="Line Graph across Start, Middle, End phases"
                fig={graphs.phase_accuracy}
                loading={loading}
              />
              <ChartCard
                title="Graph 4: Correctness Breakdown"
                subtitle="Bar Chart of response correctness ratings"
                fig={graphs.correctness_breakdown}
                loading={loading}
              />
              <ChartCard
                title="Graph 5: Response Time Trend"
                subtitle="Line Graph of latency across sequential turns"
                fig={graphs.response_time_trend}
                loading={loading}
              />
              <ChartCard
                title="Graph 6: Rating Distribution"
                subtitle="Bar Chart of 1–4 star rating votes"
                fig={graphs.rating_distribution}
                loading={loading}
              />
              <div className="lg:col-span-2">
                <ChartCard
                  title="Graph 7: Response Length Preference"
                  subtitle="Pie Chart of length preference distribution"
                  fig={graphs.length_preference}
                  loading={loading}
                />
              </div>
            </div>
          )}
        </section>

        {/* Analytical Data Tables Section (FR19: All 6 Prescribed Tables) */}
        {showTables && (
          <section className="space-y-6 pt-2">
            <div className="flex items-center gap-2 border-b border-white/5 pb-2">
              <TableCellsIcon className="w-5 h-5 text-brand-400" />
              <h2 className="text-sm font-semibold text-zinc-100 uppercase tracking-wider">
                FR19 Structured Analytical Data Tables (All 6 Tables)
              </h2>
            </div>

            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
              {/* Table 1: Topic vs Accuracy */}
              <div className="rounded-2xl bg-zinc-900/70 border border-white/5 p-4 sm:p-5 shadow-lg overflow-x-auto">
                <h3 className="text-xs font-semibold text-zinc-300 uppercase tracking-wide mb-3">
                  Table 1: Topic vs. Accuracy
                </h3>
                <table className="w-full text-left text-xs">
                  <thead>
                    <tr className="border-b border-white/10 text-zinc-400">
                      <th className="pb-2 font-medium">Domain Topic</th>
                      <th className="pb-2 font-medium text-center">Messages</th>
                      <th className="pb-2 font-medium text-center">Correct</th>
                      <th className="pb-2 font-medium text-center">Partial</th>
                      <th className="pb-2 font-medium text-center">Incorrect</th>
                      <th className="pb-2 font-medium text-right">Accuracy</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-white/5 text-zinc-300">
                    {(tables.topic_accuracy_table || []).length === 0 ? (
                      <tr>
                        <td colSpan={6} className="py-4 text-center text-zinc-500">
                          No topic data recorded yet
                        </td>
                      </tr>
                    ) : (
                      tables.topic_accuracy_table.map((row, idx) => (
                        <tr key={idx} className="hover:bg-white/5 transition-colors">
                          <td className="py-2.5 font-medium text-zinc-200">{row.topic}</td>
                          <td className="py-2.5 text-center">{row.messages_count}</td>
                          <td className="py-2.5 text-center text-emerald-400">{row.correct}</td>
                          <td className="py-2.5 text-center text-amber-400">{row.partially_correct}</td>
                          <td className="py-2.5 text-center text-rose-400">{row.incorrect}</td>
                          <td className="py-2.5 text-right font-semibold text-brand-300">
                            {row.accuracy_pct}
                          </td>
                        </tr>
                      ))
                    )}
                  </tbody>
                </table>
              </div>

              {/* Table 2: Reply Correctness Summary */}
              <div className="rounded-2xl bg-zinc-900/70 border border-white/5 p-4 sm:p-5 shadow-lg overflow-x-auto">
                <h3 className="text-xs font-semibold text-zinc-300 uppercase tracking-wide mb-3">
                  Table 2: Reply Correctness Evaluation
                </h3>
                <table className="w-full text-left text-xs">
                  <thead>
                    <tr className="border-b border-white/10 text-zinc-400">
                      <th className="pb-2 font-medium">Evaluation Metric</th>
                      <th className="pb-2 font-medium text-center">Count</th>
                      <th className="pb-2 font-medium text-right">Percentage</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-white/5 text-zinc-300">
                    {(tables.reply_correctness_table || []).map((row, idx) => (
                      <tr key={idx} className="hover:bg-white/5 transition-colors">
                        <td className="py-2.5 font-medium text-zinc-200">{row.metric}</td>
                        <td className="py-2.5 text-center">{row.count}</td>
                        <td className="py-2.5 text-right font-semibold text-brand-300">
                          {row.percentage}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

              {/* Table 3: Phase-Wise Accuracy */}
              <div className="rounded-2xl bg-zinc-900/70 border border-white/5 p-4 sm:p-5 shadow-lg overflow-x-auto">
                <h3 className="text-xs font-semibold text-zinc-300 uppercase tracking-wide mb-3">
                  Table 3: Phase-Wise Dialogue Accuracy (FR16)
                </h3>
                <table className="w-full text-left text-xs">
                  <thead>
                    <tr className="border-b border-white/10 text-zinc-400">
                      <th className="pb-2 font-medium">Session Phase</th>
                      <th className="pb-2 font-medium text-center">Turns</th>
                      <th className="pb-2 font-medium text-center">Correct</th>
                      <th className="pb-2 font-medium text-center">Partial</th>
                      <th className="pb-2 font-medium text-center">Incorrect</th>
                      <th className="pb-2 font-medium text-right">Accuracy</th>
                      <th className="pb-2 font-medium text-right">Avg Latency</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-white/5 text-zinc-300">
                    {(tables.phase_accuracy_table || []).map((row, idx) => (
                      <tr key={idx} className="hover:bg-white/5 transition-colors">
                        <td className="py-2.5 font-medium text-zinc-200">{row.phase}</td>
                        <td className="py-2.5 text-center">{row.turns_count}</td>
                        <td className="py-2.5 text-center text-emerald-400">{row.correct}</td>
                        <td className="py-2.5 text-center text-amber-400">{row.partially_correct}</td>
                        <td className="py-2.5 text-center text-rose-400">{row.incorrect}</td>
                        <td className="py-2.5 text-right font-semibold text-brand-300">
                          {row.accuracy_pct}
                        </td>
                        <td className="py-2.5 text-right text-zinc-400">{row.avg_latency_ms}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

              {/* Table 4: Response Time Summary */}
              <div className="rounded-2xl bg-zinc-900/70 border border-white/5 p-4 sm:p-5 shadow-lg overflow-x-auto">
                <h3 className="text-xs font-semibold text-zinc-300 uppercase tracking-wide mb-3">
                  Table 4: Response Time Latency Summary
                </h3>
                <table className="w-full text-left text-xs">
                  <thead>
                    <tr className="border-b border-white/10 text-zinc-400">
                      <th className="pb-2 font-medium">Latency Metric</th>
                      <th className="pb-2 font-medium text-right">Recorded Duration</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-white/5 text-zinc-300">
                    {(tables.response_time_table || []).map((row, idx) => (
                      <tr key={idx} className="hover:bg-white/5 transition-colors">
                        <td className="py-2.5 font-medium text-zinc-200">{row.metric}</td>
                        <td className="py-2.5 text-right font-semibold text-sky-300">
                          {row.value_ms}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

              {/* Table 5: Rating Distribution Table (FR19) */}
              <div className="rounded-2xl bg-zinc-900/70 border border-white/5 p-4 sm:p-5 shadow-lg overflow-x-auto">
                <h3 className="text-xs font-semibold text-zinc-300 uppercase tracking-wide mb-3">
                  Table 5: User Rating Distribution (FR19)
                </h3>
                <table className="w-full text-left text-xs">
                  <thead>
                    <tr className="border-b border-white/10 text-zinc-400">
                      <th className="pb-2 font-medium">Star Rating</th>
                      <th className="pb-2 font-medium text-center">Votes Count</th>
                      <th className="pb-2 font-medium text-right">Percentage</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-white/5 text-zinc-300">
                    {(tables.rating_distribution_table || []).map((row, idx) => (
                      <tr key={idx} className="hover:bg-white/5 transition-colors">
                        <td className="py-2.5 font-medium text-zinc-200 flex items-center gap-1.5">
                          <StarIcon className="w-3.5 h-3.5 text-amber-400" />
                          <span>{row.rating_label}</span>
                        </td>
                        <td className="py-2.5 text-center">{row.votes_count}</td>
                        <td className="py-2.5 text-right font-semibold text-amber-300">
                          {row.percentage}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

              {/* Table 6: Response Length Preference Table (FR19) */}
              <div className="rounded-2xl bg-zinc-900/70 border border-white/5 p-4 sm:p-5 shadow-lg overflow-x-auto">
                <h3 className="text-xs font-semibold text-zinc-300 uppercase tracking-wide mb-3">
                  Table 6: Response Length Preference (FR19)
                </h3>
                <table className="w-full text-left text-xs">
                  <thead>
                    <tr className="border-b border-white/10 text-zinc-400">
                      <th className="pb-2 font-medium">Length Style</th>
                      <th className="pb-2 font-medium text-center">Responses Count</th>
                      <th className="pb-2 font-medium text-right">Percentage</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-white/5 text-zinc-300">
                    {(tables.length_preference_table || []).map((row, idx) => (
                      <tr key={idx} className="hover:bg-white/5 transition-colors">
                        <td className="py-2.5 font-medium text-zinc-200">{row.length_type}</td>
                        <td className="py-2.5 text-center">{row.responses_count}</td>
                        <td className="py-2.5 text-right font-semibold text-brand-300">
                          {row.percentage}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          </section>
        )}
      </main>
    </div>
  )
}
