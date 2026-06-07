import { Link } from 'react-router-dom'
import { Bars3Icon, ChartBarIcon } from '@heroicons/react/24/outline'

export default function TopBar({ title, onOpenSidebar }) {
  return (
    <header className="sticky top-0 z-20 flex items-center gap-3 h-14 px-4 sm:px-6 bg-zinc-950/70 backdrop-blur-xl border-b border-white/5">
      <button
        type="button"
        onClick={onOpenSidebar}
        className="lg:hidden p-2 -ml-2 rounded-lg text-zinc-300 hover:bg-white/5"
        aria-label="Open sidebar"
      >
        <Bars3Icon className="w-5 h-5" />
      </button>
      <h1 className="flex-1 text-sm font-medium text-zinc-200 truncate">
        {title || 'New chat'}
      </h1>
      <Link
        to="/analytics"
        className="p-2 -mr-2 rounded-lg text-zinc-300 hover:bg-white/5 inline-flex items-center gap-1.5"
        aria-label="Analytics"
        title="Analytics"
      >
        <ChartBarIcon className="w-5 h-5" />
        <span className="hidden sm:inline text-sm">Analytics</span>
      </Link>
    </header>
  )
}
