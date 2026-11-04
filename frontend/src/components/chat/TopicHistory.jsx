import {
  ArrowLeftIcon,
  TagIcon,
  LockClosedIcon,
  ArrowPathIcon,
  ClockIcon,
} from '@heroicons/react/24/outline'
import MessageBubble from './MessageBubble'
import Pagination from '../ui/Pagination'
import { useTopicHistory } from '../../hooks/useTopicHistory'

function formatTopicName(name) {
  if (!name) return ''
  return name.replace(/\s*>\s*/g, ' › ')
}

export default function TopicHistory({
  sessionId,
  topic,
  onBack,
  feedback = {},
}) {
  const topicId = topic?.id
  const {
    topic: loadedTopic,
    turns,
    page,
    pageSize,
    totalTurns,
    totalPages,
    loading,
    error,
    setPage,
    refetch,
  } = useTopicHistory(sessionId, topicId)

  const topicName = loadedTopic?.name || topic?.name || 'Topic History'

  return (
    <div className="flex-1 flex flex-col h-full overflow-hidden bg-zinc-950/40">
      {/* Topic History Header */}
      <div className="shrink-0 px-4 sm:px-6 py-3 border-b border-white/5 bg-zinc-950/80 backdrop-blur flex items-center justify-between gap-4">
        <div className="flex items-center gap-3 min-w-0">
          <button
            type="button"
            onClick={onBack}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium bg-brand-500/15 text-brand-300 ring-1 ring-brand-400/30 hover:bg-brand-500/25 transition-all cursor-pointer shrink-0"
            title="Return to the active live conversation"
          >
            <ArrowLeftIcon className="w-3.5 h-3.5" />
            <span>Back to Live Chat</span>
          </button>

          <div className="flex items-center gap-2 min-w-0">
            <TagIcon className="w-4 h-4 text-brand-400 shrink-0" />
            <h2 className="text-sm font-semibold text-zinc-100 truncate">
              {formatTopicName(topicName)}
            </h2>
            <span className="hidden sm:inline-flex items-center text-[11px] px-2 py-0.5 rounded-full bg-white/5 text-zinc-400 ring-1 ring-white/10 shrink-0">
              {totalTurns} {totalTurns === 1 ? 'turn' : 'turns'}
            </span>
          </div>
        </div>

        <div className="flex items-center gap-2 shrink-0">
          <span className="inline-flex items-center gap-1 text-[11px] px-2.5 py-1 rounded-full bg-zinc-900 text-zinc-400 ring-1 ring-white/10 font-medium">
            <LockClosedIcon className="w-3 h-3 text-zinc-500" />
            <span className="hidden sm:inline">Historical Archive</span>
            <span>(Read-Only)</span>
          </span>
        </div>
      </div>

      {/* Main Content Area */}
      <div className="flex-1 overflow-y-auto px-4 sm:px-6 py-6 space-y-8">
        <div className="max-w-3xl mx-auto">
          {error ? (
            <div className="p-4 rounded-xl bg-red-500/10 ring-1 ring-red-500/25 text-red-300 text-sm flex items-center justify-between gap-4">
              <span>{error}</span>
              <button
                type="button"
                onClick={refetch}
                className="inline-flex items-center gap-1.5 px-3 py-1 rounded-lg bg-red-500/20 hover:bg-red-500/30 text-white text-xs font-medium cursor-pointer"
              >
                <ArrowPathIcon className="w-3.5 h-3.5" />
                <span>Retry</span>
              </button>
            </div>
          ) : loading && turns.length === 0 ? (
            <div className="flex flex-col items-center justify-center py-20 text-zinc-500 text-sm gap-2">
              <ClockIcon className="w-6 h-6 animate-spin text-brand-400" />
              <span>Loading topic turn history…</span>
            </div>
          ) : turns.length === 0 ? (
            <div className="text-center py-16 text-sm text-zinc-500">
              No message turns recorded for this topic yet.
            </div>
          ) : (
            <div className="space-y-6">
              {turns.map((turn, index) => {
                const turnNumber = (page - 1) * pageSize + index + 1
                return (
                  <div
                    key={turn.turn_id || index}
                    className="p-4 rounded-2xl bg-zinc-900/50 ring-1 ring-white/5 space-y-4 transition-all hover:ring-white/10"
                  >
                    <div className="flex items-center justify-between text-[11px] font-medium text-zinc-500 pb-2 border-b border-white/5">
                      <span className="uppercase tracking-wider text-brand-300/80 font-semibold">
                        Turn #{turnNumber}
                      </span>
                      <span>
                        {turn.ts
                          ? new Date(turn.ts).toLocaleTimeString([], {
                              hour: '2-digit',
                              minute: '2-digit',
                            })
                          : ''}
                      </span>
                    </div>

                    <div className="space-y-4">
                      {/* User message */}
                      <MessageBubble
                        message={turn.user_message}
                        streaming={false}
                        readOnly={true}
                      />
                      {/* Assistant message */}
                      <MessageBubble
                        message={turn.assistant_message}
                        streaming={false}
                        feedback={feedback[turn.assistant_message?.id]}
                        readOnly={true}
                      />
                    </div>
                  </div>
                )
              })}

              {/* Pagination Controls */}
              <Pagination
                page={page}
                totalPages={totalPages}
                onPageChange={setPage}
                disabled={loading}
              />

              {/* Bottom Quick Return */}
              <div className="pt-2 text-center">
                <button
                  type="button"
                  onClick={onBack}
                  className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl text-xs font-medium bg-zinc-900 hover:bg-zinc-800 text-zinc-300 hover:text-white ring-1 ring-white/10 transition-all cursor-pointer"
                >
                  <ArrowLeftIcon className="w-3.5 h-3.5" />
                  <span>Return to Live Conversation</span>
                </button>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  )
}

