/**
 * Real chat state backed by the FastAPI + Ollama backend.
 */
import { useCallback, useEffect, useState } from 'react'
import { useSelector } from 'react-redux'
import toast from 'react-hot-toast'
import { api } from '../api/client'
import { store } from '../redux/store'
import { logout, selectIsAuthenticated } from '../redux/authSlice'

const BASE_URL = import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000'

const uid = () => Math.random().toString(36).slice(2, 10)

export function useChat() {
  const isAuth = useSelector(selectIsAuthenticated)
  const [sessions, setSessions] = useState([])
  const [selectedId, setSelectedId] = useState(null)
  const [selectedTopic, setSelectedTopic] = useState(null)
  const [messagesBySession, setMessagesBySession] = useState({})
  const [feedbackBySession, setFeedbackBySession] = useState({})
  const [isStreaming, setIsStreaming] = useState(false)

  const allMessages = selectedId ? messagesBySession[selectedId] ?? [] : []
  const feedback = selectedId ? feedbackBySession[selectedId] ?? {} : {}

  // Filter messages when a specific topic is selected in the UI
  const messages = selectedTopic
    ? allMessages.filter(
        (m) => m.topic === selectedTopic || (typeof m.id === 'string' && m.id.startsWith('tmp-')),
      )
    : allMessages

  // Compute topic counts across all messages in the active session
  const topicCounts = allMessages.reduce((acc, m) => {
    if (m.topic && !(typeof m.id === 'string' && m.id.startsWith('tmp-'))) {
      acc[m.topic] = (acc[m.topic] || 0) + 1
    }
    return acc
  }, {})

  const lastMsg = allMessages[allMessages.length - 1]
  const awaitingFeedback =
    !isStreaming &&
    lastMsg?.role === 'assistant' &&
    typeof lastMsg.id === 'string' &&
    !lastMsg.id.startsWith('tmp-') &&
    !feedback[lastMsg.id]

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
    setSelectedTopic(null)
  }, [])

  const newSession = useCallback(() => {
    setSelectedId(null)
    setSelectedTopic(null)
  }, [])

  const sendMessage = useCallback(
    async (text) => {
      const trimmed = (text || '').trim()
      if (!trimmed || isStreaming || awaitingFeedback) return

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
          {
            id: tempUserId,
            session_id: sid,
            role: 'user',
            content: trimmed,
            topic: selectedTopic || undefined,
            ts: nowIso,
          },
          {
            id: tempAssistantId,
            session_id: sid,
            role: 'assistant',
            content: '',
            topic: selectedTopic || undefined,
            ts: nowIso,
          },
        ],
      }))
      setIsStreaming(true)

      try {
        const token = store.getState().auth.token
        const response = await fetch(`${BASE_URL}/chat/sessions/${sid}/messages`, {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
            ...(token ? { Authorization: `Bearer ${token}` } : {}),
          },
          body: JSON.stringify({
            content: trimmed,
            active_topic: selectedTopic || null,
          }),
        })

        if (!response.ok) {
          if (response.status === 401) {
            store.dispatch(logout())
          }
          const err = await response.json().catch(() => ({}))
          throw new Error(err.detail || 'Send failed')
        }

        const reader = response.body.getReader()
        const decoder = new TextDecoder()
        let buffer = ''
        let finished = false

        while (true) {
          const { value, done } = await reader.read()
          if (done) break
          buffer += decoder.decode(value, { stream: true })

          const lines = buffer.split('\n')
          buffer = lines.pop() ?? ''

          for (const line of lines) {
            if (!line.startsWith('data: ')) continue
            let event
            try { event = JSON.parse(line.slice(6)) } catch { continue }

            if (event.t !== undefined) {
              setMessagesBySession((m) => ({
                ...m,
                [sid]: (m[sid] ?? []).map((msg) =>
                  msg.id === tempAssistantId
                    ? { ...msg, content: msg.content + event.t }
                    : msg,
                ),
              }))
            } else if (event.done) {
              finished = true
              setMessagesBySession((m) => ({
                ...m,
                [sid]: (m[sid] ?? []).map((msg) => {
                  if (msg.id === tempUserId) return event.user_message
                  if (msg.id === tempAssistantId) return event.assistant_message
                  return msg
                }),
              }))
              if (
                selectedTopic &&
                event.assistant_message?.topic &&
                event.assistant_message.topic !== selectedTopic
              ) {
                setSelectedTopic(event.assistant_message.topic)
              }
              setSessions((s) => {
                const idx = s.findIndex((x) => x.id === sid)
                if (idx < 0) return s
                return [event.session, ...s.slice(0, idx), ...s.slice(idx + 1)]
              })
            } else if (event.error) {
              throw new Error(event.error)
            }
          }
        }

        if (!finished) {
          throw new Error('Connection closed before the reply finished')
        }
      } catch (e) {
        toast.error(e.message || 'Send failed')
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
    [selectedId, selectedTopic, isStreaming, awaitingFeedback],
  )

  const terminateSession = useCallback(
    async (sid) => {
      const targetId = sid || selectedId
      if (!targetId) return null
      try {
        const { data } = await api.post(`/chat/sessions/${targetId}/terminate`)
        setSessions((s) => s.map((item) => (item.id === targetId ? data : item)))
        toast.success('Session terminated. Analytics summary saved permanently!')
        return data
      } catch (e) {
        toast.error(e.response?.data?.detail || 'Could not terminate session')
        throw e
      }
    },
    [selectedId],
  )

  const currentSession = sessions.find((s) => s.id === selectedId)

  return {
    sessions,
    selectedId,
    currentSession,
    selectedTopic,
    setSelectedTopic,
    messages,
    allMessagesCount: allMessages.length,
    topicCounts,
    feedback,
    isStreaming,
    awaitingFeedback,
    selectSession,
    newSession,
    sendMessage,
    terminateSession,
    recordFeedback,
  }
}
