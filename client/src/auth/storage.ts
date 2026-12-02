import type { Session } from '../types'

const KEY = 'drs26.session'
export const SESSION_CHANGED = 'drs26:session-changed'

export function loadSession(): Session | null {
  try {
    const raw = localStorage.getItem(KEY)
    return raw ? (JSON.parse(raw) as Session) : null
  } catch {
    return null
  }
}

export function saveSession(session: Session): void {
  localStorage.setItem(KEY, JSON.stringify(session))
  window.dispatchEvent(new Event(SESSION_CHANGED))
}

export function clearSession(): void {
  localStorage.removeItem(KEY)
  window.dispatchEvent(new Event(SESSION_CHANGED))
}
