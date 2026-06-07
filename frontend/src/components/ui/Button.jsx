import { cn } from '../../lib/cn'

const variants = {
  primary:
    'bg-brand-500 hover:bg-brand-400 active:bg-brand-600 text-white shadow-lg shadow-brand-900/30 focus-visible:ring-brand-400',
  secondary:
    'bg-white/5 hover:bg-white/10 text-zinc-100 ring-1 ring-white/10 focus-visible:ring-white/30',
  ghost:
    'bg-transparent hover:bg-white/5 text-zinc-300 hover:text-zinc-100 focus-visible:ring-white/20',
  danger:
    'bg-red-500/90 hover:bg-red-500 text-white focus-visible:ring-red-400',
}

const sizes = {
  sm: 'h-8 px-3 text-xs',
  md: 'h-10 px-4 text-sm',
  lg: 'h-11 px-5 text-sm',
}

export default function Button({
  variant = 'primary',
  size = 'md',
  className = '',
  loading = false,
  disabled,
  children,
  ...rest
}) {
  return (
    <button
      {...rest}
      disabled={disabled || loading}
      className={cn(
        'inline-flex items-center justify-center gap-2 rounded-xl font-medium',
        'transition-all duration-150 ease-out',
        'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-offset-0',
        'disabled:opacity-50 disabled:cursor-not-allowed',
        variants[variant],
        sizes[size],
        className,
      )}
    >
      {loading && (
        <span className="inline-block w-3.5 h-3.5 border-2 border-current border-r-transparent rounded-full animate-spin" />
      )}
      {children}
    </button>
  )
}
