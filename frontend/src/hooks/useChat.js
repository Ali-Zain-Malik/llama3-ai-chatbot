/**
 * Real chat state backed by the FastAPI + Ollama backend.
 */
import { useCallback, useEffect, useState } from 'react'
import { useSelector } from 'react-redux'
import toast from 'react-hot-toast'
import { api } from '../api/client'
import { selectIsAuthenticated } from '../redux/authSlice'

const uid = () => Math.random().toString(36).slice(2, 10)

export function useChat() {
  const isAuth = useSelector(selectIsAuthenticated)
  const [sessions, setSessions] = useState([])
  const [selectedId, setSelectedId] = useState(null)
  const [messagesBySession, setMessagesBySession] = useState({})
  const [feedbackBySession, setFeedbackBySession] = useState({})
  const [isStreaming, setIsStreaming] = useState(false)

  const messages = selectedId ? messagesBySession[selectedId] ?? [] : []
  const feedback = selectedId ? feedbackBySession[selectedId] ?? {} : {}

  useEffect(() => {
    if (!isAuth) return
    let cancelled = false
    api
      .get('/chat/sessions')
      .then((r) => {
        if (!cancelled) setSessions(r.data)
      })
      .catch((e) => {
        if (!cancelled) toast.error(e.response?.data?.detail || 'Could not load chats')
      })
    return () => {
      cancelled = true
    }
  }, [isAuth])

  useEffect(() => {
    if (!selectedId) return
    if (messagesBySession[selectedId]) return
    let cancelled = false
    Promise.all([
      api.get(`/chat/sessions/${selectedId}/messages`),
      api.get(`/feedback`, { params: { session_id: selectedId } }),
    ])
      .then(([msgsRes, fbRes]) => {
        if (cancelled) return
        setMessagesBySession((m) => ({ ...m, [selectedId]: msgsRes.data }))
        const fbMap = Object.fromEntries(fbRes.data.map((f) => [f.message_id, f]))
        setFeedbackBySession((m) => ({ ...m, [selectedId]: fbMap }))
      })
      .catch((e) => {
        if (cancelled) return
        toast.error(e.response?.data?.detail || 'Could not load messages')
      })
    return () => {
      cancelled = true
    }
  }, [selectedId, messagesBySession])

  const recordFeedback = useCallback((fb) => {
    setFeedbackBySession((m) => {
      const sid = String(fb.session_id)
      return { ...m, [sid]: { ...(m[sid] ?? {}), [fb.message_id]: fb } }
    })
  }, [])

  const selectSession = useCallback((id) => {
    setSelectedId(id)
  }, [])

  const newSession = useCallback(() => {
    setSelectedId(null)
  }, [])

  const sendMessage = useCallback(
    async (text) => {
      const trimmed = (text || '').trim()
      if (!trimmed || isStreaming) return

      let sid = selectedId
      if (!sid) {
        try {
          const { data } = await api.post('/chat/sessions')
          sid = data.id
          setSessions((s) => [data, ...s])
          setMessagesBySession((m) => ({ ...m, [sid]: [] }))
          setSelectedId(sid)
        } catch (e) {
          toast.error(e.response?.data?.detail || 'Could not start chat')
          return
        }
      }

      const tempUserId = 'tmp-u-' + uid()
      const tempAssistantId = 'tmp-a-' + uid()
      const nowIso = new Date().toISOString()
      setMessagesBySession((m) => ({
        ...m,
        [sid]: [
          ...(m[sid] ?? []),
          { id: tempUserId, session_id: sid, role: 'user', content: trimmed, ts: nowIso },
          { id: tempAssistantId, session_id: sid, role: 'assistant', content: '', ts: nowIso },
        ],
      }))
      setIsStreaming(true)

      try {
        const { data } = await api.post(`/chat/sessions/${sid}/messages`, { content: trimmed })
        setMessagesBySession((m) => ({
          ...m,
          [sid]: (m[sid] ?? []).map((msg) => {
            if (msg.id === tempUserId) return data.user_message
            if (msg.id === tempAssistantId) return data.assistant_message
            return msg
          }),
        }))
        setSessions((s) => {
          const idx = s.findIndex((x) => x.id === sid)
          if (idx < 0) return s
          return [data.session, ...s.slice(0, idx), ...s.slice(idx + 1)]
        })
      } catch (e) {
        toast.error(e.response?.data?.detail || 'Send failed')
        setMessagesBySession((m) => ({
          ...m,
          [sid]: (m[sid] ?? []).filter(
            (msg) => msg.id !== tempUserId && msg.id !== tempAssistantId,
          ),
        }))
      } finally {
        setIsStreaming(false)
      }
    },
    [selectedId, isStreaming],
  )

  return {
    sessions,
    selectedId,
    messages,
    feedback,
    isStreaming,
    selectSession,
    newSession,
    sendMessage,
    recordFeedback,
  }
}
