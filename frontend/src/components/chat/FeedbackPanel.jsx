import { useState } from 'react'
import { StarIcon as StarOutline } from '@heroicons/react/24/outline'
import { StarIcon as StarFilled } from '@heroicons/react/24/solid'
import toast from 'react-hot-toast'
import { api } from '../../api/client'
import { cn } from '../../lib/cn'

const CORRECTNESS_OPTIONS = [
  { value: 'correct', label: 'Correct' },
  { value: 'partially', label: 'Partially' },
  { value: 'incorrect', label: 'Incorrect' },
]

const LENGTH_OPTIONS = [
  { value: 'too_short', label: 'Too short' },
  { value: 'just_right', label: 'Just right' },
  { value: 'too_long', label: 'Too long' },
]

export default function FeedbackPanel({ messageId, existing, onSaved }) {
  const [rating, setRating] = useState(existing?.rating ?? 0)
  const [correctness, setCorrectness] = useState(existing?.correctness ?? null)
  const [lengthType, setLengthType] = useState(existing?.length_type ?? null)
  const [hovered, setHovered] = useState(0)
  const [saving, setSaving] = useState(false)
  const [saved, setSaved] = useState(!!existing)

  const canSubmit = rating > 0 && correctness && lengthType && !saving

  const submit = async () => {
    if (!canSubmit) return
    setSaving(true)
    try {
      const { data } = await api.post('/feedback', {
        message_id: messageId,
        rating,
        correctness,
        length_type: lengthType,
      })
      setSaved(true)
      onSaved?.(data)
      toast.success('Feedback saved')
    } catch (err) {
      toast.error(err.response?.data?.detail || 'Could not save feedback')
    } finally {
      setSaving(false)
    }
  }

  return (
    <div className="mt-3 rounded-xl bg-white/[0.03] ring-1 ring-white/5 px-3 py-2.5 text-xs">
      <div className="flex items-center justify-between mb-2">
        <span className="text-zinc-400 font-medium">Rate this response</span>
        {saved && <span className="text-brand-300">✓ saved</span>}
      </div>

      <div className="flex items-center gap-1 mb-2" onMouseLeave={() => setHovered(0)}>
        {[1, 2, 3, 4, 5].map((n) => {
          const active = (hovered || rating) >= n
          const Icon = active ? StarFilled : StarOutline
          return (
            <button
              key={n}
              type="button"
              onClick={() => setRating(n)}
              onMouseEnter={() => setHovered(n)}
              className={cn(
                'p-0.5 transition-colors',
                active ? 'text-amber-400' : 'text-zinc-600 hover:text-zinc-400',
              )}
              aria-label={`${n} star${n > 1 ? 's' : ''}`}
            >
              <Icon className="w-4 h-4" />
            </button>
          )
        })}
      </div>

      <div className="flex flex-wrap items-center gap-1.5 mb-2">
        <span className="text-zinc-500 w-20 shrink-0">Correctness:</span>
        {CORRECTNESS_OPTIONS.map((o) => (
          <button
            key={o.value}
            type="button"
            onClick={() => setCorrectness(o.value)}
            className={cn(
              'px-2 py-1 rounded-md ring-1 transition-colors',
              correctness === o.value
                ? 'bg-brand-500/20 ring-brand-400/40 text-brand-100'
                : 'bg-transparent ring-white/10 text-zinc-400 hover:bg-white/5 hover:text-zinc-200',
            )}
          >
            {o.label}
          </button>
        ))}
      </div>

      <div className="flex flex-wrap items-center gap-1.5 mb-3">
        <span className="text-zinc-500 w-20 shrink-0">Length:</span>
        {LENGTH_OPTIONS.map((o) => (
          <button
            key={o.value}
            type="button"
            onClick={() => setLengthType(o.value)}
            className={cn(
              'px-2 py-1 rounded-md ring-1 transition-colors',
              lengthType === o.value
                ? 'bg-brand-500/20 ring-brand-400/40 text-brand-100'
                : 'bg-transparent ring-white/10 text-zinc-400 hover:bg-white/5 hover:text-zinc-200',
            )}
          >
            {o.label}
          </button>
        ))}
      </div>

      <button
        type="button"
        onClick={submit}
        disabled={!canSubmit}
        className={cn(
          'px-3 py-1 rounded-md text-xs font-medium transition-colors',
          canSubmit
            ? 'bg-brand-500 hover:bg-brand-400 text-white'
            : 'bg-zinc-800 text-zinc-500 cursor-not-allowed',
        )}
      >
        {saving ? 'Saving…' : saved ? 'Update' : 'Save feedback'}
      </button>
    </div>
  )
}
