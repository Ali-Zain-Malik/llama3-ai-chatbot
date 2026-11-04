import { useEffect, useRef, useState } from 'react'
import {
  ChevronDownIcon,
  TagIcon,
  ClockIcon,
} from '@heroicons/react/24/outline'
import { cn } from '../../lib/cn'

function formatTopicName(name) {
  if (!name) return ''
  return name.replace(/\s*>\s*/g, ' › ')
}

export default function TopicDropdown({
  topics = [],
  viewTopic = null,
  onOpenTopic,
  onCloseTopic,
}) {
  const [open, setOpen] = useState(false)
  const menuRef = useRef(null)

  useEffect(() => {
    function handleClickOutside(e) {
      if (menuRef.current && !menuRef.current.contains(e.target)) {
        setOpen(false)
      }
    }
    function handleKeyDown(e) {
      if (e.key === 'Escape') setOpen(false)
    }

    if (open) {
      document.addEventListener('mousedown', handleClickOutside)
      document.addEventListener('keydown', handleKeyDown)
    }
    return () => {
      document.removeEventListener('mousedown', handleClickOutside)
      document.removeEventListener('keydown', handleKeyDown)
    }
  }, [open])

  return (
    <div className="relative inline-block text-left" ref={menuRef}>
      <button
        type="button"
        onClick={() => setOpen((prev) => !prev)}
        className={cn(
          'inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium transition-all cursor-pointer select-none',
          viewTopic
            ? 'bg-brand-500/15 text-brand-300 ring-1 ring-brand-400/30 hover:bg-brand-500/25'
            : 'bg-zinc-900 text-zinc-300 ring-1 ring-white/10 hover:bg-zinc-800 hover:text-white',
        )}
        aria-expanded={open}
        aria-haspopup="true"
      >
        {viewTopic ? (
          <>
            <ClockIcon className="w-3.5 h-3.5 text-brand-400 shrink-0" />
            <span className="truncate max-w-[150px] sm:max-w-[200px]">
              {formatTopicName(viewTopic.name)}
            </span>
          </>
        ) : (
          <>
            <TagIcon className="w-3.5 h-3.5 text-zinc-400 shrink-0" />
            <span>Topics ({topics.length})</span>
          </>
        )}
        <ChevronDownIcon
          className={cn('w-3.5 h-3.5 transition-transform duration-150', open && 'rotate-180')}
        />
      </button>

      {open && (
        <div
          role="menu"
          className="absolute right-0 mt-1.5 w-72 rounded-xl bg-zinc-900/95 backdrop-blur-xl ring-1 ring-white/10 shadow-2xl z-50 py-1.5 overflow-hidden animate-in fade-in zoom-in-95 duration-100"
        >
          {/* Option: Live Conversation */}
          <button
            type="button"
            role="menuitem"
            onClick={() => {
              onCloseTopic?.()
              setOpen(false)
            }}
            className={cn(
              'w-full flex items-center justify-between px-3 py-2 text-xs transition-colors cursor-pointer text-left',
              !viewTopic
                ? 'bg-white/10 text-brand-300 font-medium'
                : 'text-zinc-300 hover:bg-white/5 hover:text-white',
            )}
          >
            <div className="flex items-center gap-2">
              <span className="w-2 h-2 rounded-full bg-emerald-400 animate-pulse shrink-0" />
              <span>Live Conversation</span>
            </div>
            {!viewTopic && (
              <span className="text-[10px] text-zinc-500 font-normal">Active</span>
            )}
          </button>

          <div className="border-t border-white/5 my-1" />

          <div className="px-3 py-1 text-[10px] uppercase font-semibold tracking-wider text-zinc-500">
            Topic History View ({topics.length})
          </div>

          <div className="max-h-64 overflow-y-auto py-0.5">
            {topics.length === 0 ? (
              <div className="px-3 py-4 text-center text-xs text-zinc-500">
                No topics recorded yet in this chat
              </div>
            ) : (
              topics.map((t) => {
                const isSelected = viewTopic && (viewTopic.id === t.id || viewTopic.name === t.name)
                return (
                  <button
                    key={t.id || t.name}
                    type="button"
                    role="menuitem"
                    onClick={() => {
                      onOpenTopic?.(t)
                      setOpen(false)
                    }}
                    className={cn(
                      'w-full flex items-center justify-between px-3 py-2 text-xs transition-colors cursor-pointer text-left',
                      isSelected
                        ? 'bg-brand-500/20 text-brand-200 font-medium'
                        : 'text-zinc-300 hover:bg-white/5 hover:text-white',
                    )}
                  >
                    <div className="flex items-center gap-2 min-w-0 pr-2">
                      <TagIcon className="w-3.5 h-3.5 text-zinc-500 shrink-0" />
                      <span className="truncate">{formatTopicName(t.name)}</span>
                    </div>
                    {t.turn_count != null && (
                      <span className="shrink-0 text-[10px] px-1.5 py-0.5 rounded-full bg-white/5 text-zinc-400 ring-1 ring-white/5">
                        {t.turn_count} {t.turn_count === 1 ? 'turn' : 'turns'}
                      </span>
                    )}
                  </button>
                )
              })
            )}
          </div>
        </div>
      )}
    </div>
  )
}

