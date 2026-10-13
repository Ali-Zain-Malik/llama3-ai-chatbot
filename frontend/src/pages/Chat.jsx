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
    recordFeedback,
  } = useChat()

  const [sidebarOpen, setSidebarOpen] = useState(false)
  const currentSession = sessions.find((s) => s.id === selectedId)
  const isEmpty = !selectedId || allMessagesCount === 0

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
          onSelectTopic={setSelectedTopic}
          onOpenSidebar={() => setSidebarOpen(true)}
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
          selectedTopic={selectedTopic}
          onClearTopic={() => setSelectedTopic(null)}
        />
      </main>
    </div>
  )
}
