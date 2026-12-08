import { useEffect, useMemo, useState, type ReactNode } from 'react'
import { logout } from '../api/auth'
import type { User } from '../types'
import { AuthContext, type AuthState } from './context'
import { SESSION_CHANGED, clearSession, loadSession, saveSession } from './storage'

/** Odjava: Engine stavlja token na crnu listu, pa se sesija briše i na klijentu. */
function signOut() {
  void logout().then(clearSession)
}

function updateUser(user: User) {
  const current = loadSession()
  if (current) {
    saveSession({ ...current, user })
  }
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [session, setSession] = useState(loadSession)

  useEffect(() => {
    const refresh = () => setSession(loadSession())
    window.addEventListener(SESSION_CHANGED, refresh)
    window.addEventListener('storage', refresh) // promena u drugom tabu
    return () => {
      window.removeEventListener(SESSION_CHANGED, refresh)
      window.removeEventListener('storage', refresh)
    }
  }, [])

  const value = useMemo<AuthState>(
    () => ({ user: session?.user ?? null, signIn: saveSession, signOut, updateUser }),
    [session],
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}
