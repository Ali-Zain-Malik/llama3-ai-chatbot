import { forwardRef } from 'react'
import { cn } from '../../lib/cn'

const Input = forwardRef(function Input(
  { label, hint, error, className = '', ...props },
  ref,
) {
  return (
    <label className="block">
      {label && (
        <span className="block text-xs font-medium text-zinc-400 mb-1.5">{label}</span>
      )}
      <input
        ref={ref}
        {...props}
        className={cn(
          'w-full h-11 px-3.5 rounded-xl bg-zinc-900/60 text-zinc-100 placeholder:text-zinc-500',
          'ring-1 ring-white/5 hover:ring-white/10',
          'focus:outline-none focus:ring-2 focus:ring-brand-500/60 focus:bg-zinc-900',
          'transition-all duration-150',
          error && 'ring-red-500/60 focus:ring-red-500/60',
          className,
        )}
      />
      {hint && !error && <span className="block text-xs text-zinc-500 mt-1.5">{hint}</span>}
      {error && <span className="block text-xs text-red-400 mt-1.5">{error}</span>}
    </label>
  )
})

export default Input
