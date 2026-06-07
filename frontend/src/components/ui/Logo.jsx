import { cn } from '../../lib/cn'

export default function Logo({ size = 'md', className = '' }) {
  const sizeMap = {
    sm: 'w-7 h-7',
    md: 'w-9 h-9',
    lg: 'w-14 h-14',
  }
  return (
    <div
      className={cn(
        'relative inline-flex items-center justify-center rounded-xl',
        'bg-gradient-to-br from-brand-400 via-brand-500 to-brand-700',
        'shadow-lg shadow-brand-900/40 ring-1 ring-white/10',
        sizeMap[size],
        className,
      )}
      aria-hidden
    >
      <svg viewBox="0 0 24 24" fill="none" className="w-1/2 h-1/2 text-white">
        <path
          d="M12 2.5c.7 0 1.3.5 1.5 1.2l.6 2.4a3 3 0 0 0 2.3 2.3l2.4.6a1.6 1.6 0 0 1 0 3.1l-2.4.6a3 3 0 0 0-2.3 2.3l-.6 2.4a1.6 1.6 0 0 1-3.1 0l-.6-2.4a3 3 0 0 0-2.3-2.3l-2.4-.6a1.6 1.6 0 0 1 0-3.1l2.4-.6A3 3 0 0 0 9.9 6.1l.6-2.4c.2-.7.8-1.2 1.5-1.2Z"
          fill="currentColor"
        />
      </svg>
    </div>
  )
}
