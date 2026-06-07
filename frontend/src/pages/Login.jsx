import { useNavigate, useLocation } from 'react-router-dom'
import { useDispatch } from 'react-redux'
import { GoogleLogin } from '@react-oauth/google'
import toast from 'react-hot-toast'
import { api } from '../api/client'
import { setCredentials } from '../redux/authSlice'
import AuthLayout from '../components/layout/AuthLayout'

export default function Login() {
  const dispatch = useDispatch()
  const navigate = useNavigate()
  const location = useLocation()
  const from = location.state?.from?.pathname || '/'
  const googleClientId = import.meta.env.VITE_GOOGLE_CLIENT_ID

  const handleGoogle = async (cred) => {
    try {
      const { data } = await api.post('/auth/google', { credential: cred.credential })
      dispatch(setCredentials(data))
      toast.success(`Signed in as ${data.user.name}`)
      navigate(from, { replace: true })
    } catch (err) {
      toast.error(err.response?.data?.detail || 'Google sign-in failed')
    }
  }

  return (
    <AuthLayout
      title="Welcome"
      subtitle="Sign in with Google to start chatting"
    >
      {googleClientId ? (
        <div className="flex justify-center">
          <GoogleLogin
            onSuccess={handleGoogle}
            onError={() => toast.error('Google sign-in failed')}
            theme="filled_black"
            shape="pill"
            size="large"
            text="signin_with"
          />
        </div>
      ) : (
        <p className="text-xs text-zinc-500 text-center">
          Set <code className="text-zinc-400">VITE_GOOGLE_CLIENT_ID</code> in <code className="text-zinc-400">frontend/.env</code> to enable Google sign-in.
        </p>
      )}
    </AuthLayout>
  )
}
