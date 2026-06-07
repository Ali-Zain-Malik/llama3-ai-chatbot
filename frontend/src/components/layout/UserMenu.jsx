import { useEffect, useRef, useState } from 'react'
import { useDispatch, useSelector } from 'react-redux'
import { useNavigate } from 'react-router-dom'
import { logout, selectUser } from '../../redux/authSlice'
import { ArrowRightOnRectangleIcon, ChevronUpDownIcon } from '@heroicons/react/24/outline'

export default function UserMenu() {
  const user = useSelector(selectUser)
  const dispatch = useDispatch()
  const navigate = useNavigate()
  const [open, setOpen] = useState(false)
  const ref = useRef(null)

  useEffect(() => {
    const onClick = (e) => {
      if (!ref.current?.contains(e.target)) setOpen(false)
    }
    document.addEventListener('mousedown', onClick)
    return () => document.removeEventListener('mousedown', onClick)
  }, [])

  const handleLogout = () => {
    dispatch(logout())
    navigate('/login')
  }

  const initial = (user?.name || user?.email || '?').trim().charAt(0).toUpperCase()

  return (
    <div className="relative" ref={ref}>
      <button
        type="button"
        onClick={() => setOpen((v) => !v)}
        className="w-full flex items-center gap-3 rounded-xl px-2 py-2 hover:bg-white/5 transition-colors"
      >
        {user?.profile_picture ? (
          <img src={user.profile_picture} alt="" className="w-8 h-8 rounded-lg ring-1 ring-white/10 object-cover" />
        ) : (
          <div className="w-8 h-8 rounded-lg bg-zinc-800 ring-1 ring-white/10 grid place-items-center text-sm font-medium text-zinc-200">
            {initial}
          </div>
        )}
        <div className="flex-1 min-w-0 text-left">
          <div className="text-sm font-medium text-zinc-100 truncate">{user?.name}</div>
          <div className="text-xs text-zinc-500 truncate">{user?.email}</div>
        </div>
        <ChevronUpDownIcon className="w-4 h-4 text-zinc-500 shrink-0" />
      </button>

      {open && (
        <div className="absolute bottom-full left-0 right-0 mb-2 rounded-xl bg-zinc-900 ring-1 ring-white/10 shadow-2xl shadow-black/50 py-1 animate-fade-in">
          <button
            onClick={handleLogout}
            className="w-full flex items-center gap-2.5 px-3 py-2 text-sm text-zinc-200 hover:bg-white/5 transition-colors"
          >
            <ArrowRightOnRectangleIcon className="w-4 h-4" />
            Sign out
          </button>
        </div>
      )}
    </div>
  )
}
