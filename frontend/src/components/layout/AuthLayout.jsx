import Logo from '../ui/Logo'

export default function AuthLayout({ title, subtitle, children, footer }) {
  return (
    <div className="min-h-full bg-grid relative overflow-hidden">
      <div className="absolute inset-0 pointer-events-none bg-gradient-to-b from-transparent via-transparent to-zinc-950" />
      <div className="relative min-h-full flex items-center justify-center px-4 py-12">
        <div className="w-full max-w-md animate-slide-up">
          <div className="flex flex-col items-center mb-8">
            <Logo size="lg" />
            <h1 className="mt-4 text-2xl font-semibold tracking-tight text-zinc-50">{title}</h1>
            {subtitle && <p className="mt-1.5 text-sm text-zinc-400">{subtitle}</p>}
          </div>

          <div className="rounded-2xl bg-zinc-950/70 backdrop-blur-xl ring-1 ring-white/5 shadow-2xl shadow-black/50 p-6">
            {children}
          </div>

          {footer && (
            <p className="mt-6 text-center text-sm text-zinc-400">{footer}</p>
          )}
        </div>
      </div>
    </div>
  )
}
