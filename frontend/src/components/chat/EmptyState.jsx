import { useSelector } from 'react-redux'
import Logo from '../ui/Logo'
import { selectUser } from '../../redux/authSlice'
import { SparklesIcon, CodeBracketIcon, BookOpenIcon, BeakerIcon } from '@heroicons/react/24/outline'

const suggestions = [
  { icon: SparklesIcon, title: 'Brainstorm with me', prompt: 'Help me brainstorm names for a new SaaS product about productivity.' },
  { icon: CodeBracketIcon, title: 'Show me a code example', prompt: 'Write a code example of async/await in Python.' },
  { icon: BookOpenIcon, title: 'Explain a concept', prompt: 'Explain how JWTs work in simple terms.' },
  { icon: BeakerIcon, title: 'Try something', prompt: 'What can you do?' },
]

export default function EmptyState({ onPick }) {
  const user = useSelector(selectUser)
  const firstName = (user?.name || '').split(' ')[0] || 'there'

  return (
    <div className="flex-1 flex flex-col items-center justify-center px-4 py-12 animate-fade-in">
      <Logo size="lg" className="mb-6" />
      <h1 className="text-3xl sm:text-4xl font-semibold tracking-tight text-zinc-50 text-center">
        Hi {firstName}, how can I help today?
      </h1>
      <p className="mt-2 text-sm text-zinc-400 text-center max-w-md">
        Start a conversation or pick a suggestion below. Replies stream from your local LLaMA 3.
      </p>

      <div className="mt-10 grid grid-cols-1 sm:grid-cols-2 gap-3 w-full max-w-2xl">
        {suggestions.map(({ icon: Icon, title, prompt }) => (
          <button
            key={title}
            onClick={() => onPick(prompt)}
            className="group text-left rounded-2xl bg-zinc-900/60 hover:bg-zinc-900 ring-1 ring-white/5 hover:ring-white/15 px-4 py-3.5 transition-all hover:-translate-y-0.5 hover:shadow-lg hover:shadow-black/30"
          >
            <div className="flex items-start gap-3">
              <div className="shrink-0 w-9 h-9 rounded-lg bg-white/5 ring-1 ring-white/10 grid place-items-center group-hover:bg-brand-500/15 group-hover:ring-brand-400/30 transition-colors">
                <Icon className="w-4.5 h-4.5 text-zinc-300 group-hover:text-brand-200" />
              </div>
              <div className="min-w-0">
                <div className="text-sm font-medium text-zinc-100">{title}</div>
                <div className="text-xs text-zinc-400 mt-0.5 line-clamp-2">{prompt}</div>
              </div>
            </div>
          </button>
        ))}
      </div>
    </div>
  )
}
