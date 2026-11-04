import { useState } from 'react'
import Sidebar from '../components/layout/Sidebar'
import TopBar from '../components/layout/TopBar'
import MessageList from '../components/chat/MessageList'
import PromptInput from '../components/chat/PromptInput'
import EmptyState from '../components/chat/EmptyState'
import TopicHistory from '../components/chat/TopicHistory'
import { useChat } from '../hooks/useChat'

export default function Chat() {
  const {
    sessions,
    selectedId,
    viewTopic,
    openTopic,
    closeTopic,
    messages,
    allMessagesCount,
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
        viewTopic={viewTopic}
        onSelect={selectSession}
        onOpenTopic={openTopic}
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
          allMessagesCount={allMessagesCount}
          viewTopic={viewTopic}
          sessionStatus={currentSession?.status || 'active'}
          onOpenTopic={openTopic}
          onCloseTopic={closeTopic}
          onOpenSidebar={() => setSidebarOpen(true)}
          onTerminateSession={handleTerminateSession}
        />

        {viewTopic && selectedId ? (
          <TopicHistory
            sessionId={selectedId}
            topic={viewTopic}
            onBack={closeTopic}
            feedback={feedback}
          />
        ) : isEmpty ? (
          <EmptyState onPick={(prompt) => sendMessage(prompt)} />
        ) : (
          <MessageList
            messages={messages}
            isStreaming={isStreaming}
            feedback={feedback}
            onFeedbackSaved={recordFeedback}
          />
        )}

        <PromptInput
          onSend={sendMessage}
          isStreaming={isStreaming}
          awaitingFeedback={awaitingFeedback}
          isTerminated={isTerminated}
          isViewingHistory={Boolean(viewTopic)}
          viewTopicName={viewTopic?.name || ''}
          onBackToChat={closeTopic}
        />
      </main>
    </div>
  )
}
