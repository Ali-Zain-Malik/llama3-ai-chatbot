import { Link } from 'react-router-dom'
import {
  Bars3Icon,
  ChartBarIcon,
  CheckBadgeIcon,
  StopCircleIcon,
  TagIcon,
} from '@heroicons/react/24/outline'
import { cn } from '../../lib/cn'

function formatTopicLabel(topic) {
  if (!topic) return ''
  return topic.replace(/\s*>\s*/g, ' › ')
}

export default function TopBar({
  title,
  topic,
  topics = [],
  topicCounts = {},
  allMessagesCount = 0,
  selectedTopic = null,
  sessionStatus = 'active',
  onSelectTopic,
  onOpenSidebar,
  onTerminateSession,
}) {
  const availableTopics = Array.from(
    new Set([...(topics || []), ...Object.keys(topicCounts || {})].filter(Boolean)),
  )

  return (
    <header className="sticky top-0 z-20 bg-zinc-950/80 backdrop-blur-xl border-b border-white/5">
      <div className="flex items-center gap-3 h-14 px-4 sm:px-6">
        <button
          type="button"
          onClick={onOpenSidebar}
          className="lg:hidden p-2 -ml-2 rounded-lg text-zinc-300 hover:bg-white/5"
          aria-label="Open sidebar"
        >
          <Bars3Icon className="w-5 h-5" />
        </button>
        <div className="flex-1 min-w-0 flex items-center gap-2">
          <h1 className="text-sm font-medium text-zinc-200 truncate">
            {title || 'New chat'}
          </h1>
          {topic && (
            <span className="shrink-0 text-[11px] font-medium px-2.5 py-0.5 rounded-full bg-brand-500/15 text-brand-300 ring-1 ring-brand-400/30">
              {formatTopicLabel(topic)}
            </span>
          )}
        </div>
        <div className="flex items-center gap-2">
          {sessionStatus === 'terminated' ? (
            <span className="inline-flex items-center gap-1 text-[11px] font-medium px-2.5 py-0.5 rounded-full bg-amber-500/10 text-amber-300 ring-1 ring-amber-400/30">
              <CheckBadgeIcon className="w-3.5 h-3.5" />
              <span>Terminated</span>
            </span>
          ) : (
            allMessagesCount > 0 &&
            onTerminateSession && (
              <button
                type="button"
                onClick={onTerminateSession}
                className="px-2.5 py-1 text-xs rounded-lg bg-red-500/10 text-red-400 hover:bg-red-500/20 ring-1 ring-red-500/30 transition-colors inline-flex items-center gap-1 font-medium cursor-pointer"
                title="End this conversation and archive analytics summary (FR22)"
              >
                <StopCircleIcon className="w-4 h-4" />
                <span className="hidden sm:inline">End Session</span>
              </button>
            )
          )}
          <Link
            to="/analytics"
            className="p-2 -mr-2 rounded-lg text-zinc-300 hover:bg-white/5 inline-flex items-center gap-1.5"
            aria-label="Analytics"
            title="Analytics"
          >
            <ChartBarIcon className="w-5 h-5" />
            <span className="hidden sm:inline text-sm">Analytics</span>
          </Link>
        </div>
      </div>

      {availableTopics.length > 0 && (
        <div className="px-4 sm:px-6 pb-2.5 flex items-center gap-1.5 overflow-x-auto no-scrollbar">
          <span className="inline-flex items-center gap-1 text-[11px] text-zinc-500 mr-1 shrink-0">
            <TagIcon className="w-3.5 h-3.5" />
            <span>Topics:</span>
          </span>
          <button
            type="button"
            onClick={() => onSelectTopic?.(null)}
            className={cn(
              'shrink-0 text-xs px-2.5 py-1 rounded-lg transition-all inline-flex items-center gap-1.5 cursor-pointer',
              selectedTopic === null
                ? 'bg-brand-500 text-white font-medium shadow-sm shadow-brand-900/40'
                : 'bg-zinc-900/90 text-zinc-400 hover:text-zinc-200 hover:bg-zinc-800 ring-1 ring-white/5',
            )}
          >
            <span>All Topics</span>
            {allMessagesCount > 0 && (
              <span
                className={cn(
                  'text-[10px] px-1.5 py-0.2 rounded-full',
                  selectedTopic === null ? 'bg-white/20 text-white' : 'bg-white/5 text-zinc-400',
                )}
              >
                {allMessagesCount}
              </span>
            )}
          </button>

          {availableTopics.map((t) => {
            const isSelected = selectedTopic === t
            const count = topicCounts[t] || 0
            return (
              <button
                key={t}
                type="button"
                onClick={() => onSelectTopic?.(isSelected ? null : t)}
                className={cn(
                  'shrink-0 text-xs px-2.5 py-1 rounded-lg transition-all inline-flex items-center gap-1.5 cursor-pointer',
                  isSelected
                    ? 'bg-brand-500 text-white font-medium shadow-sm shadow-brand-900/40'
                    : 'bg-zinc-900/90 text-zinc-400 hover:text-zinc-200 hover:bg-zinc-800 ring-1 ring-white/5',
                )}
                title={`Filter conversation & lock context to ${formatTopicLabel(t)}`}
              >
                <span>{formatTopicLabel(t)}</span>
                {count > 0 && (
                  <span
                    className={cn(
                      'text-[10px] px-1.5 py-0.2 rounded-full',
                      isSelected ? 'bg-white/20 text-white' : 'bg-white/5 text-zinc-400',
                    )}
                  >
                    {count}
                  </span>
                )}
              </button>
            )
          })}
        </div>
      )}
    </header>
  )
}
