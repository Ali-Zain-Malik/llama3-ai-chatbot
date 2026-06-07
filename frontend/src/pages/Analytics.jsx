import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import factoryMod from 'react-plotly.js/factory'
import plotlyMod from 'plotly.js-dist-min'
import { ArrowLeftIcon } from '@heroicons/react/24/outline'
import toast from 'react-hot-toast'
import { api } from '../api/client'

// CJS modules under Vite's interop sometimes resolve to `{default: x}` instead
// of `x`. Unwrap defensively so we get the real function / namespace either way.
const createPlotlyComponent = factoryMod?.default ?? factoryMod
const Plotly = plotlyMod?.default ?? plotlyMod
const Plot = createPlotlyComponent(Plotly)

const CHARTS = [
  { id: 'feedback', path: '/analytics/feedback-distribution', title: 'Feedback distribution' },
  { id: 'topics', path: '/analytics/topic-breakdown', title: 'Topic breakdown' },
  { id: 'volume', path: '/analytics/message-volume', title: 'Message volume over time' },
]

function ChartCard({ title, fig, loading, error }) {
  return (
    <section className="rounded-2xl bg-zinc-900/60 ring-1 ring-white/5 p-4 sm:p-6">
      {loading ? (
        <div className="h-[360px] flex items-center justify-center text-sm text-zinc-500">
          Loading {title.toLowerCase()}…
        </div>
      ) : error ? (
        <div className="h-[360px] flex flex-col items-center justify-center gap-2 text-sm">
          <div className="text-red-400">Couldn't load {title.toLowerCase()}</div>
          <div className="text-xs text-zinc-500">{error}</div>
        </div>
      ) : fig ? (
        <Plot
          data={fig.data}
          layout={{ ...fig.layout, autosize: true, height: 360 }}
          config={{ responsive: true, displaylogo: false, displayModeBar: false }}
          useResizeHandler
          style={{ width: '100%', height: '360px' }}
        />
      ) : null}
    </section>
  )
}

export default function Analytics() {
  const [state, setState] = useState({
    feedback: { fig: null, loading: true, error: null },
    topics: { fig: null, loading: true, error: null },
    volume: { fig: null, loading: true, error: null },
  })

  useEffect(() => {
    let cancelled = false
    for (const c of CHARTS) {
      api
        .get(c.path)
        .then((r) => {
          if (cancelled) return
          setState((s) => ({ ...s, [c.id]: { fig: r.data, loading: false, error: null } }))
        })
        .catch((e) => {
          if (cancelled) return
          const msg = e.response?.data?.detail || e.message || 'Request failed'
          setState((s) => ({ ...s, [c.id]: { fig: null, loading: false, error: msg } }))
          toast.error(`${c.title}: ${msg}`)
        })
    }
    return () => {
      cancelled = true
    }
  }, [])

  return (
    <div className="flex flex-col h-full">
      <header className="sticky top-0 z-20 flex items-center gap-3 h-14 px-4 sm:px-6 bg-zinc-950/70 backdrop-blur-xl border-b border-white/5">
        <Link
          to="/"
          className="p-2 -ml-2 rounded-lg text-zinc-300 hover:bg-white/5 inline-flex items-center gap-1.5"
          aria-label="Back to chat"
        >
          <ArrowLeftIcon className="w-5 h-5" />
          <span className="text-sm">Chat</span>
        </Link>
        <h1 className="flex-1 text-sm font-medium text-zinc-200">Analytics</h1>
      </header>

      <main className="flex-1 overflow-y-auto">
        <div className="max-w-4xl mx-auto px-4 sm:px-6 py-6 space-y-4">
          <p className="text-xs text-zinc-500">
            Charts populate as you chat and rate responses. Topic breakdown clusters your
            sessions by user-message content using TF-IDF + KMeans.
          </p>
          {CHARTS.map((c) => (
            <ChartCard
              key={c.id}
              title={c.title}
              fig={state[c.id].fig}
              loading={state[c.id].loading}
              error={state[c.id].error}
            />
          ))}
        </div>
      </main>
    </div>
  )
}
