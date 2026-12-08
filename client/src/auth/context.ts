import { createContext, useContext } from 'react'
import type { Session, User } from '../types'

export interface AuthState {
  user: User | null
  signIn: (session: Session) => void
  signOut: () => void
  /** Posle izmene profila: novi podaci korisnika, isti token. */
  updateUser: (user: User) => void
}

export const AuthContext = createContext<AuthState | null>(null)

export function useAuth(): AuthState {
  const state = useContext(AuthContext)
  if (!state) {
    throw new Error('useAuth se koristi samo unutar AuthProvider-a')
  }
  return state
}
