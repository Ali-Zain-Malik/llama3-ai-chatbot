import { useEffect, useRef } from 'react'
import MessageBubble from './MessageBubble'

export default function MessageList({
  messages,
  isStreaming,
  feedback,
  onFeedbackSaved,
  selectedTopic,
  onSelectTopic,
}) {
  const bottomRef = useRef(null)
  const containerRef = useRef(null)
  const lastLen = useRef(0)

  useEffect(() => {
    const el = containerRef.current
    if (!el) return
    const nearBottom = el.scrollHeight - el.scrollTop - el.clientHeight < 200
    const grew = messages.length !== lastLen.current
    lastLen.current = messages.length
    if (nearBottom || grew) {
      bottomRef.current?.scrollIntoView({ behavior: grew ? 'smooth' : 'auto', block: 'end' })
    }
  }, [messages, isStreaming])

  return (
    <div
      ref={containerRef}
      className="flex-1 overflow-y-auto"
    >
      <div className="max-w-3xl mx-auto px-4 sm:px-6 py-8 space-y-6">
        {messages.map((m, i) => (
          <MessageBubble
            key={m.id}
            message={m}
            streaming={isStreaming && i === messages.length - 1 && m.role === 'assistant'}
            feedback={feedback?.[m.id]}
            onFeedbackSaved={onFeedbackSaved}
            selectedTopic={selectedTopic}
            onSelectTopic={onSelectTopic}
          />
        ))}
        <div ref={bottomRef} />
      </div>
    </div>
  )
}
