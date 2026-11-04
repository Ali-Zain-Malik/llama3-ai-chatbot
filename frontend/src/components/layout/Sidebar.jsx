import { useMemo, useState } from 'react'
import {
  PlusIcon,
  MagnifyingGlassIcon,
  ChatBubbleLeftRightIcon,
  ChevronRightIcon,
  ChevronDownIcon,
  TagIcon,
  XMarkIcon,
} from '@heroicons/react/24/outline'
import Logo from '../ui/Logo'
import UserMenu from './UserMenu'
import { cn } from '../../lib/cn'

function formatTopicLabel(topic) {
  if (!topic) return ''
  return topic.replace(/\s*>\s*/g, ' › ')
}

function groupByDate(sessions) {
  const groups = { Today: [], Yesterday: [], 'Last 7 days': [], Older: [] }
  const now = new Date()
  const startOfToday = new Date(now.getFullYear(), now.getMonth(), now.getDate()).getTime()
  const startOfYesterday = startOfToday - 24 * 60 * 60 * 1000
  const sevenDaysAgo = startOfToday - 7 * 24 * 60 * 60 * 1000

  for (const s of sessions) {
    const t = new Date(s.updated_at).getTime()
    if (t >= startOfToday) groups['Today'].push(s)
    else if (t >= startOfYesterday) groups['Yesterday'].push(s)
    else if (t >= sevenDaysAgo) groups['Last 7 days'].push(s)
    else groups['Older'].push(s)
  }
  return groups
}

export default function Sidebar({
  sessions,
  selectedId,
  viewTopic = null,
  onSelect,
  onOpenTopic,
  onNew,
  open,
  onClose,
}) {
  const [query, setQuery] = useState('')
  const [expandedSessions, setExpandedSessions] = useState({})

  const toggleExpand = (e, sid) => {
    e.stopPropagation()
    setExpandedSessions((prev) => ({ ...prev, [sid]: !prev[sid] }))
  }

  const filtered = useMemo(() => {
    if (!query.trim()) return sessions
    const q = query.toLowerCase()
    return sessions.filter((s) => {
      const matchTitle = s.title.toLowerCase().includes(q)
      const matchLabel = s.topic_label && s.topic_label.toLowerCase().includes(q)
      const matchTopics = s.topics?.some((t) => t.name.toLowerCase().includes(q))
      return matchTitle || matchLabel || matchTopics
    })
  }, [sessions, query])

  const grouped = useMemo(() => groupByDate(filtered), [filtered])

  return (
    <>
      <div
        className={cn(
          'lg:hidden fixed inset-0 bg-black/60 backdrop-blur-sm z-30 transition-opacity',
          open ? 'opacity-100' : 'opacity-0 pointer-events-none',
        )}
        onClick={onClose}
      />

      <aside
        className={cn(
          'fixed lg:static inset-y-0 left-0 z-40 w-72 bg-zinc-950/95 lg:bg-zinc-950/60 backdrop-blur-xl',
          'ring-1 ring-white/5 lg:ring-0 lg:border-r lg:border-white/5',
          'flex flex-col transition-transform duration-200 ease-out',
          open ? 'translate-x-0' : '-translate-x-full lg:translate-x-0',
        )}
      >
        <div className="flex items-center justify-between px-4 pt-4 pb-3">
          <div className="flex items-center gap-2.5">
            <Logo size="sm" />
            <span className="text-sm font-semibold text-zinc-100 tracking-tight">
              Multi-Turn AI Chatbot
            </span>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="lg:hidden p-1.5 rounded-lg text-zinc-400 hover:text-zinc-100 hover:bg-white/5"
            aria-label="Close sidebar"
          >
            <XMarkIcon className="w-5 h-5" />
          </button>
        </div>

        <div className="px-3">
          <button
            type="button"
            onClick={onNew}
            className="w-full flex items-center gap-2 h-10 px-3 rounded-xl bg-brand-500 hover:bg-brand-400 text-white text-sm font-medium shadow-lg shadow-brand-900/30 transition-all hover:shadow-xl hover:shadow-brand-900/40 active:scale-[0.98] cursor-pointer"
          >
            <PlusIcon className="w-4 h-4" />
            New chat
          </button>
        </div>

        <div className="px-3 mt-3">
          <div className="relative">
            <MagnifyingGlassIcon className="w-4 h-4 absolute left-3 top-1/2 -translate-y-1/2 text-zinc-500" />
            <input
              type="text"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Search chats or topics…"
              className="w-full h-9 pl-9 pr-3 rounded-lg bg-white/5 ring-1 ring-transparent hover:ring-white/10 focus:ring-white/15 focus:bg-white/[0.07] focus:outline-none text-sm text-zinc-200 placeholder:text-zinc-500 transition-all"
            />
          </div>
        </div>

        <nav className="flex-1 overflow-y-auto mt-2 px-2 pb-2">
          {Object.entries(grouped).map(([label, list]) => {
            if (list.length === 0) return null
            return (
              <div key={label} className="mt-3">
                <div className="px-2 mb-1 text-[10px] uppercase tracking-wider text-zinc-500 font-medium">
                  {label}
                </div>
                <ul className="space-y-0.5">
                  {list.map((s) => {
                    const active = s.id === selectedId
                    const sessionTopics = s.topics || []
                    const hasTopics = sessionTopics.length > 0
                    const isExpanded = Boolean(expandedSessions[s.id] || (active && hasTopics))

                    return (
                      <li key={s.id} className="space-y-0.5">
                        <div
                          className={cn(
                            'group relative flex items-center gap-2 rounded-lg px-2 py-2 cursor-pointer transition-colors',
                            active
                              ? 'bg-white/10 text-zinc-100'
                              : 'text-zinc-300 hover:bg-white/5 hover:text-zinc-100',
                          )}
                          onClick={() => {
                            onSelect(s.id)
                            onClose?.()
                          }}
                        >
                          {hasTopics ? (
                            <button
                              type="button"
                              onClick={(e) => toggleExpand(e, s.id)}
                              className="p-0.5 text-zinc-500 hover:text-zinc-300 rounded hover:bg-white/10 transition-colors"
                              title={isExpanded ? 'Collapse topics' : 'Expand topics'}
                            >
                              {isExpanded ? (
                                <ChevronDownIcon className="w-3.5 h-3.5 shrink-0" />
                              ) : (
                                <ChevronRightIcon className="w-3.5 h-3.5 shrink-0" />
                              )}
                            </button>
                          ) : (
                            <ChatBubbleLeftRightIcon className="w-4 h-4 text-zinc-500 shrink-0" />
                          )}

                          <span className="flex-1 text-sm truncate">{s.title}</span>

                          {s.topic_label && !hasTopics && (
                            <span
                              className="text-[10px] px-1.5 py-0.5 rounded bg-white/5 text-zinc-400 group-hover:text-zinc-300 shrink-0 max-w-[125px] truncate"
                              title={s.topic_label}
                            >
                              {formatTopicLabel(s.topic_label)}
                            </span>
                          )}
                          {hasTopics && (
                            <span className="text-[10px] px-1.5 py-0.2 rounded-full bg-white/5 text-zinc-400 group-hover:text-zinc-300 shrink-0">
                              {sessionTopics.length} {sessionTopics.length === 1 ? 'topic' : 'topics'}
                            </span>
                          )}
                        </div>

                        {/* Collapsible Session Topic Tree */}
                        {hasTopics && isExpanded && (
                          <ul className="pl-6 pr-1 py-0.5 space-y-0.5 border-l border-white/5 ml-3">
                            {sessionTopics.map((tObj) => {
                              const isTopicActive = active && viewTopic?.id === tObj.id

                              return (
                                <li key={tObj.id}>
                                  <button
                                    type="button"
                                    onClick={(e) => {
                                      e.stopPropagation()
                                      onSelect(s.id)
                                      onOpenTopic?.(tObj)
                                      onClose?.()
                                    }}
                                    className={cn(
                                      'w-full flex items-center justify-between gap-1.5 px-2 py-1.5 rounded-md text-xs transition-colors cursor-pointer text-left',
                                      isTopicActive
                                        ? 'bg-brand-500/20 text-brand-300 font-medium'
                                        : 'text-zinc-400 hover:text-zinc-200 hover:bg-white/5',
                                    )}
                                    title={`View history for ${formatTopicLabel(tObj.name)}`}
                                  >
                                    <div className="flex items-center gap-1.5 min-w-0 pr-1">
                                      <TagIcon className="w-3 h-3 text-zinc-500 shrink-0" />
                                      <span className="truncate">{formatTopicLabel(tObj.name)}</span>
                                    </div>
                                    {tObj.turn_count != null && (
                                      <span className="shrink-0 text-[9px] px-1 py-0.2 rounded bg-white/5 text-zinc-500">
                                        {tObj.turn_count}t
                                      </span>
                                    )}
                                  </button>
                                </li>
                              )
                            })}
                          </ul>
                        )}
                      </li>
                    )
                  })}
                </ul>
              </div>
            )
          })}

          {filtered.length === 0 && (
            <div className="px-4 py-8 text-center text-xs text-zinc-500">
              {query ? 'No matches' : 'No chats yet'}
            </div>
          )}
        </nav>

        <div className="border-t border-white/5 p-2">
          <UserMenu />
        </div>
      </aside>
    </>
  )
}
