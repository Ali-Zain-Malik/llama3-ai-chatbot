import { ChevronLeftIcon, ChevronRightIcon } from '@heroicons/react/24/outline'
import { cn } from '../../lib/cn'

export default function Pagination({ page, totalPages, onPageChange, disabled = false }) {
  if (totalPages <= 1) return null

  const pages = []
  for (let i = 1; i <= totalPages; i++) {
    // Show first, last, and window around current page
    if (i === 1 || i === totalPages || (i >= page - 2 && i <= page + 2)) {
      pages.push(i)
    } else if (pages[pages.length - 1] !== '...') {
      pages.push('...')
    }
  }

  return (
    <nav
      className="flex items-center justify-center gap-1.5 py-4"
      aria-label="Pagination Navigation"
    >
      <button
        type="button"
        onClick={() => onPageChange(page - 1)}
        disabled={disabled || page <= 1}
        className={cn(
          'inline-flex items-center gap-1 px-3 py-1.5 text-xs font-medium rounded-lg transition-all',
          'bg-zinc-900 text-zinc-300 ring-1 ring-white/10 hover:bg-zinc-800 hover:text-white',
          'disabled:opacity-40 disabled:pointer-events-none cursor-pointer',
        )}
        aria-label="Previous Page"
      >
        <ChevronLeftIcon className="w-4 h-4" />
        <span className="hidden sm:inline">Previous</span>
      </button>

      <div className="flex items-center gap-1">
        {pages.map((p, idx) => {
          if (p === '...') {
            return (
              <span key={`ellipsis-${idx}`} className="px-2 py-1 text-xs text-zinc-600 select-none">
                …
              </span>
            )
          }

          const isActive = p === page
          return (
            <button
              key={p}
              type="button"
              onClick={() => onPageChange(p)}
              disabled={disabled || isActive}
              className={cn(
                'min-w-8 h-8 text-xs font-medium rounded-lg transition-all flex items-center justify-center cursor-pointer',
                isActive
                  ? 'bg-brand-500 text-white shadow-md shadow-brand-900/30 font-semibold'
                  : 'bg-zinc-900 text-zinc-400 ring-1 ring-white/5 hover:bg-zinc-800 hover:text-zinc-200',
                disabled && 'opacity-40 pointer-events-none',
              )}
              aria-current={isActive ? 'page' : undefined}
            >
              {p}
            </button>
          )
        })}
      </div>

      <button
        type="button"
        onClick={() => onPageChange(page + 1)}
        disabled={disabled || page >= totalPages}
        className={cn(
          'inline-flex items-center gap-1 px-3 py-1.5 text-xs font-medium rounded-lg transition-all',
          'bg-zinc-900 text-zinc-300 ring-1 ring-white/10 hover:bg-zinc-800 hover:text-white',
          'disabled:opacity-40 disabled:pointer-events-none cursor-pointer',
        )}
        aria-label="Next Page"
      >
        <span className="hidden sm:inline">Next</span>
        <ChevronRightIcon className="w-4 h-4" />
      </button>
    </nav>
  )
}

