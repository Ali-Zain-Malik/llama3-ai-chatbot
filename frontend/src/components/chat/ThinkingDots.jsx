export default function ThinkingDots({ className = '' }) {
  return (
    <span className={`inline-flex items-center gap-1 ${className}`} aria-label="Thinking">
      <span className="w-1.5 h-1.5 rounded-full bg-zinc-400 dot-1" />
      <span className="w-1.5 h-1.5 rounded-full bg-zinc-400 dot-2" />
      <span className="w-1.5 h-1.5 rounded-full bg-zinc-400 dot-3" />
    </span>
  )
}
