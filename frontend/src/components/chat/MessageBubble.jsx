import { useSelector } from 'react-redux'
import ThinkingDots from './ThinkingDots'
import FeedbackPanel from './FeedbackPanel'
import { selectUser } from '../../redux/authSlice'
import { cn } from '../../lib/cn'

function AssistantAvatar() {
  return (
    <div className="shrink-0 w-8 h-8 rounded-lg bg-gradient-to-br from-brand-400 via-brand-500 to-brand-700 ring-1 ring-white/10 grid place-items-center shadow-md shadow-brand-900/30">
      <svg viewBox="0 0 24 24" className="w-4 h-4 text-white" fill="currentColor">
        <path d="M12 2.5c.7 0 1.3.5 1.5 1.2l.6 2.4a3 3 0 0 0 2.3 2.3l2.4.6a1.6 1.6 0 0 1 0 3.1l-2.4.6a3 3 0 0 0-2.3 2.3l-.6 2.4a1.6 1.6 0 0 1-3.1 0l-.6-2.4a3 3 0 0 0-2.3-2.3l-2.4-.6a1.6 1.6 0 0 1 0-3.1l2.4-.6A3 3 0 0 0 9.9 6.1l.6-2.4c.2-.7.8-1.2 1.5-1.2Z" />
      </svg>
    </div>
  )
}

function UserAvatar({ user }) {
  if (user?.profile_picture) {
    return <img src={user.profile_picture} alt="" className="shrink-0 w-8 h-8 rounded-lg ring-1 ring-white/10 object-cover" />
  }
  const initial = (user?.name || user?.email || '?').trim().charAt(0).toUpperCase()
  return (
    <div className="shrink-0 w-8 h-8 rounded-lg bg-zinc-800 ring-1 ring-white/10 grid place-items-center text-zinc-200 text-sm font-medium">
      {initial}
    </div>
  )
}

export default function MessageBubble({
  message,
  streaming,
  feedback,
  onFeedbackSaved,
  selectedTopic,
  onSelectTopic,
}) {
  const user = useSelector(selectUser)
  const isUser = message.role === 'user'
  const isEmpty = !message.content || message.content.length === 0
  const isPersisted = typeof message.id === 'string' && !message.id.startsWith('tmp-')
  const showFeedback = !isUser && !streaming && !isEmpty && isPersisted
  const formattedTopic = message.topic ? message.topic.replace(/\s*>\s*/g, ' › ') : null

  return (
    <div className={cn('flex gap-3 animate-msg-in', isUser ? 'justify-end' : 'justify-start')}>
      {!isUser && <AssistantAvatar />}
      <div className={cn('min-w-0 max-w-[min(80ch,calc(100%-3rem))]', isUser && 'flex flex-col items-end')}>
        <div className="flex items-center gap-1.5 text-[11px] uppercase tracking-wider text-zinc-500 mb-1">
          <span>{isUser ? 'You' : 'Assistant'}</span>
          {formattedTopic && (
            <>
              <span className="text-zinc-700">·</span>
              <button
                type="button"
                onClick={() => onSelectTopic?.(selectedTopic === message.topic ? null : message.topic)}
                className={cn(
                  'normal-case tracking-normal px-1.5 py-0.2 rounded text-[10px] transition-colors cursor-pointer',
                  selectedTopic === message.topic
                    ? 'bg-brand-500/25 text-brand-300 ring-1 ring-brand-400/40'
                    : 'bg-zinc-900 text-zinc-400 hover:text-zinc-200 ring-1 ring-white/5',
                )}
                title={`Filter by ${formattedTopic}`}
              >
                {formattedTopic}
              </button>
            </>
          )}
        </div>
        {isUser ? (
          <div className="rounded-2xl rounded-tr-md bg-brand-500/15 ring-1 ring-brand-400/20 px-4 py-2.5 text-[15px] leading-relaxed text-zinc-100 whitespace-pre-wrap break-words">
            {message.content}
          </div>
        ) : isEmpty && streaming ? (
          <div className="py-1">
            <ThinkingDots />
          </div>
        ) : (
          <>
            <div className="text-[15px] leading-relaxed text-zinc-100 whitespace-pre-wrap break-words">
              {message.content}
            </div>
            {message.response_time_ms != null && (
              <div className="mt-1 text-[11px] text-zinc-600">
                {(message.response_time_ms / 1000).toFixed(1)}s response time
              </div>
            )}
          </>
        )}
        {showFeedback && (
          <FeedbackPanel
            messageId={message.id}
            existing={feedback}
            onSaved={onFeedbackSaved}
          />
        )}
      </div>
      {isUser && <UserAvatar user={user} />}
    </div>
  )
}
