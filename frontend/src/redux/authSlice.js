import { createSlice } from '@reduxjs/toolkit'

const STORAGE_KEY = 'llama3.auth'

function loadInitial() {
  try {
    const raw = localStorage.getItem(STORAGE_KEY)
    if (!raw) return { token: null, user: null }
    const parsed = JSON.parse(raw)
    return { token: parsed.token ?? null, user: parsed.user ?? null }
  } catch {
    return { token: null, user: null }
  }
}

function persist(state) {
  if (state.token) {
    localStorage.setItem(STORAGE_KEY, JSON.stringify({ token: state.token, user: state.user }))
  } else {
    localStorage.removeItem(STORAGE_KEY)
  }
}

const authSlice = createSlice({
  name: 'auth',
  initialState: loadInitial(),
  reducers: {
    setCredentials(state, action) {
      state.token = action.payload.access_token
      state.user = action.payload.user
      persist(state)
    },
    setUser(state, action) {
      state.user = action.payload
      persist(state)
    },
    logout(state) {
      state.token = null
      state.user = null
      persist(state)
    },
  },
})

export const { setCredentials, setUser, logout } = authSlice.actions
export default authSlice.reducer

export const selectAuth = (s) => s.auth
export const selectIsAuthenticated = (s) => Boolean(s.auth.token)
export const selectUser = (s) => s.auth.user
