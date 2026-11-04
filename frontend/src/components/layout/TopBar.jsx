import { Link } from 'react-router-dom'
import {
  Bars3Icon,
  ChartBarIcon,
  CheckBadgeIcon,
  StopCircleIcon,
  ArrowLeftIcon,
} from '@heroicons/react/24/outline'
import TopicDropdown from './TopicDropdown'

function formatTopicLabel(topic) {
  if (!topic) return ''
  return topic.replace(/\s*>\s*/g, ' › ')
}

export default function TopBar({
  title,
  topic,
  topics = [],
  allMessagesCount = 0,
  viewTopic = null,
  sessionStatus = 'active',
  onOpenTopic,
  onCloseTopic,
  onOpenSidebar,
  onTerminateSession,
}) {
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
          {viewTopic ? (
            <div className="flex items-center gap-2 min-w-0">
              <button
                type="button"
                onClick={onCloseTopic}
                className="inline-flex items-center gap-1 text-xs text-brand-400 hover:text-brand-300 font-medium transition-colors cursor-pointer shrink-0"
              >
                <ArrowLeftIcon className="w-3.5 h-3.5" />
                <span>Live Chat</span>
              </button>
              <span className="text-zinc-600">/</span>
              <span className="text-xs text-zinc-400 truncate">
                Topic History: <strong className="text-zinc-200">{formatTopicLabel(viewTopic.name)}</strong>
              </span>
            </div>
          ) : (
            <>
              <h1 className="text-sm font-medium text-zinc-200 truncate">
                {title || 'New chat'}
              </h1>
              {topic && (
                <span className="shrink-0 text-[11px] font-medium px-2.5 py-0.5 rounded-full bg-brand-500/15 text-brand-300 ring-1 ring-brand-400/30">
                  {formatTopicLabel(topic)}
                </span>
              )}
            </>
          )}
        </div>

        <div className="flex items-center gap-2">
          {topics.length > 0 && (
            <TopicDropdown
              topics={topics}
              viewTopic={viewTopic}
              onOpenTopic={onOpenTopic}
              onCloseTopic={onCloseTopic}
            />
          )}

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
    </header>
  )
}
