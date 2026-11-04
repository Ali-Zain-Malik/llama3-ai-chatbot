import { useCallback, useEffect, useState } from 'react'
import { api } from '../api/client'

const PAGE_SIZE = 10

/**
 * Paginated turn history for one topic of one session.
 *
 * - The page is stored together with the topic it belongs to, so switching topic or session falls back
 *   to page 1 without an extra effect (and without fetching the old page number for the new topic).
 * - Each result carries the request key it answers; a response for a previous request is never shown.
 */
export function useTopicHistory(sessionId, topicId) {
  const topicKey = `${sessionId}:${topicId}`
  const [pageState, setPageState] = useState({ topicKey: '', page: 1 })
  const [reloadTick, setReloadTick] = useState(0)
  const [result, setResult] = useState({ requestKey: '', topicKey: '', data: null, error: null })

  const page = pageState.topicKey === topicKey ? pageState.page : 1
  const requestKey = `${topicKey}:${page}:${reloadTick}`

  const setPage = useCallback((next) => setPageState({ topicKey, page: next }), [topicKey])
  const refetch = useCallback(() => setReloadTick((t) => t + 1), [])

  useEffect(() => {
    if (!sessionId || !topicId) return undefined
    let cancelled = false
    api
      .get(`/chat/sessions/${sessionId}/topics/${encodeURIComponent(topicId)}/turns`, {
        params: { page, page_size: PAGE_SIZE },
      })
      .then((res) => {
        if (!cancelled) setResult({ requestKey, topicKey, data: res.data, error: null })
      })
      .catch((err) => {
        if (cancelled) return
        const error = err.response?.data?.detail || err.message || 'Failed to load topic history'
        setResult({ requestKey, topicKey, data: null, error })
      })
    return () => {
      cancelled = true
    }
  }, [sessionId, topicId, page, requestKey, topicKey])

  const settled = result.requestKey === requestKey
  // Keep showing the previous page of the same topic while the next one loads
  const data = result.topicKey === topicKey ? result.data : null

  return {
    topic: data?.topic ?? null,
    turns: data?.turns ?? [],
    page,
    pageSize: data?.page_size ?? PAGE_SIZE,
    totalTurns: data?.total_turns ?? 0,
    totalPages: data?.total_pages ?? 1,
    loading: Boolean(sessionId && topicId) && !settled,
    error: settled ? result.error : null,
    setPage,
    refetch,
  }
}
