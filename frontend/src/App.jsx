import { lazy, Suspense } from 'react'
import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom'
import { useSelector } from 'react-redux'
import Login from './pages/Login'
import Chat from './pages/Chat'
import ProtectedRoute from './components/ProtectedRoute'
import { selectIsAuthenticated } from './redux/authSlice'

const Analytics = lazy(() => import('./pages/Analytics'))

function AnalyticsFallback() {
  return (
    <div className="h-full flex items-center justify-center text-sm text-zinc-500">
      Loading analytics…
    </div>
  )
}

export default function App() {
  const isAuth = useSelector(selectIsAuthenticated)
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/login" element={isAuth ? <Navigate to="/" replace /> : <Login />} />
        <Route
          path="/"
          element={
            <ProtectedRoute>
              <Chat />
            </ProtectedRoute>
          }
        />
        <Route
          path="/analytics"
          element={
            <ProtectedRoute>
              <Suspense fallback={<AnalyticsFallback />}>
                <Analytics />
              </Suspense>
            </ProtectedRoute>
          }
        />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </BrowserRouter>
  )
}
