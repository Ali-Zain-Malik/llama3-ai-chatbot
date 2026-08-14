import { useEffect, useRef, useState } from 'react'
import { PaperAirplaneIcon } from '@heroicons/react/24/solid'
import { PaperClipIcon, MicrophoneIcon } from '@heroicons/react/24/outline'
import { cn } from '../../lib/cn'

export default function PromptInput({ onSend, disabled, isStreaming, awaitingFeedback }) {
  const [value, setValue] = useState('')
  const ref = useRef(null)
  const isLocked = isStreaming || awaitingFeedback || disabled

  useEffect(() => {
    const el = ref.current
    if (!el) return
    el.style.height = 'auto'
    el.style.height = Math.min(el.scrollHeight, 220) + 'px'
  }, [value])

  const submit = () => {
    if (!value.trim() || isLocked) return
    onSend(value)
    setValue('')
  }

  const onKeyDown = (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      submit()
    }
  }

  const canSend = value.trim().length > 0 && !isLocked

  return (
    <div className="px-4 sm:px-6 pb-4 pt-2 bg-gradient-to-t from-zinc-950 via-zinc-950 to-transparent">
      {awaitingFeedback && (
        <div className="max-w-3xl mx-auto mb-2 text-center text-xs text-amber-400/80 bg-amber-400/5 ring-1 ring-amber-400/15 rounded-xl py-1.5 px-3">
          Rate the response above before sending your next message
        </div>
      )}
      <div className="max-w-3xl mx-auto">
        <div
          className={cn(
            'group flex items-end gap-2 rounded-2xl bg-zinc-900/80 backdrop-blur ring-1 ring-white/10',
            'shadow-2xl shadow-black/40 transition-all',
            awaitingFeedback
              ? 'opacity-50 cursor-not-allowed'
              : 'focus-within:ring-brand-500/50 focus-within:bg-zinc-900',
          )}
        >
          <button
            type="button"
            disabled
            title="Attach (coming soon)"
            className="ml-2 mb-2 p-2 rounded-lg text-zinc-500 hover:text-zinc-300 hover:bg-white/5 disabled:opacity-40 disabled:cursor-not-allowed transition-colors"
          >
            <PaperClipIcon className="w-5 h-5" />
          </button>
          <textarea
            ref={ref}
            value={value}
            onChange={(e) => !isLocked && setValue(e.target.value)}
            onKeyDown={onKeyDown}
            rows={1}
            readOnly={isLocked}
            placeholder={awaitingFeedback ? 'Submit feedback to continue…' : 'Ask chatbot…'}
            className="flex-1 min-h-[24px] max-h-[220px] resize-none bg-transparent text-zinc-100 placeholder:text-zinc-500 py-3 px-1 focus:outline-none text-[15px] leading-6"
          />
          <button
            type="button"
            disabled
            title="Voice (coming soon)"
            className="mb-2 p-2 rounded-lg text-zinc-500 hover:text-zinc-300 hover:bg-white/5 disabled:opacity-40 disabled:cursor-not-allowed transition-colors"
          >
            <MicrophoneIcon className="w-5 h-5" />
          </button>
          <button
            type="button"
            onClick={submit}
            disabled={!canSend}
            className={cn(
              'mr-2 mb-2 inline-flex items-center justify-center w-9 h-9 rounded-xl transition-all',
              canSend
                ? 'bg-brand-500 hover:bg-brand-400 text-white shadow-md shadow-brand-900/40 scale-100 hover:scale-105'
                : 'bg-zinc-800 text-zinc-500 cursor-not-allowed',
            )}
            aria-label="Send"
          >
            <PaperAirplaneIcon className="w-4 h-4" />
          </button>
        </div>
        <p className="mt-2 text-center text-[11px] text-zinc-500">
          <kbd className="px-1.5 py-0.5 rounded bg-zinc-800/80 ring-1 ring-white/5 text-zinc-400">Enter</kbd> to send ·{' '}
          <kbd className="px-1.5 py-0.5 rounded bg-zinc-800/80 ring-1 ring-white/5 text-zinc-400">Shift</kbd> +{' '}
          <kbd className="px-1.5 py-0.5 rounded bg-zinc-800/80 ring-1 ring-white/5 text-zinc-400">Enter</kbd> for newline · powered by local LLaMA 3
        </p>
      </div>
    </div>
  )
}
