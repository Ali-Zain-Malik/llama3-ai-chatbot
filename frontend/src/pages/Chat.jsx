import { useState } from 'react'
import Sidebar from '../components/layout/Sidebar'
import TopBar from '../components/layout/TopBar'
import MessageList from '../components/chat/MessageList'
import PromptInput from '../components/chat/PromptInput'
import EmptyState from '../components/chat/EmptyState'
import { useChat } from '../hooks/useChat'

export default function Chat() {
  const {
    sessions,
    selectedId,
    selectedTopic,
    setSelectedTopic,
    messages,
    allMessagesCount,
    topicCounts,
    feedback,
    isStreaming,
    awaitingFeedback,
    selectSession,
    newSession,
    sendMessage,
    terminateSession,
    recordFeedback,
  } = useChat()

  const [sidebarOpen, setSidebarOpen] = useState(false)
  const currentSession = sessions.find((s) => s.id === selectedId)
  const isTerminated = currentSession?.status === 'terminated'
  const isEmpty = !selectedId || allMessagesCount === 0

  const handleTerminateSession = () => {
    if (!currentSession) return
    const confirmed = window.confirm(
      'Are you sure you want to end this chat session? This will finalize all analytical metrics and archive the session summary.',
    )
    if (confirmed) {
      terminateSession(currentSession.id)
    }
  }

  return (
    <div className="flex h-full">
      <Sidebar
        sessions={sessions}
        selectedId={selectedId}
        onSelect={selectSession}
        onNew={() => {
          newSession()
          setSidebarOpen(false)
        }}
        open={sidebarOpen}
        onClose={() => setSidebarOpen(false)}
      />

      <main className="flex-1 min-w-0 flex flex-col">
        <TopBar
          title={currentSession?.title}
          topic={currentSession?.topic_label}
          topics={currentSession?.topics || []}
          topicCounts={topicCounts}
          allMessagesCount={allMessagesCount}
          selectedTopic={selectedTopic}
          sessionStatus={currentSession?.status || 'active'}
          onSelectTopic={setSelectedTopic}
          onOpenSidebar={() => setSidebarOpen(true)}
          onTerminateSession={handleTerminateSession}
        />

        {isEmpty ? (
          <EmptyState onPick={(prompt) => sendMessage(prompt)} />
        ) : (
          <MessageList
            messages={messages}
            isStreaming={isStreaming}
            feedback={feedback}
            onFeedbackSaved={recordFeedback}
            selectedTopic={selectedTopic}
            onSelectTopic={setSelectedTopic}
          />
        )}

        <PromptInput
          onSend={sendMessage}
          isStreaming={isStreaming}
          awaitingFeedback={awaitingFeedback}
          isTerminated={isTerminated}
          selectedTopic={selectedTopic}
          onClearTopic={() => setSelectedTopic(null)}
        />
      </main>
    </div>
  )
}
