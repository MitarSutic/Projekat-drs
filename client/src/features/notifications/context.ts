import { createContext, useContext } from 'react'
import type { AppNotification } from '../../api/notifications'

/** Poruka koja iskače na bilo kojoj stranici. */
export type Toast = Pick<AppNotification, 'id' | 'type' | 'message' | 'trailId'>

export interface NotificationsState {
  /** null dok se lista ne učita (i kad niko nije prijavljen). */
  notifications: AppNotification[] | null
  unreadCount: number
  /** Greška poslednjeg učitavanja ili null. */
  error: string | null
  toasts: Toast[]
  reload: () => Promise<void>
  markRead: (id: number) => Promise<void>
  closeToast: (id: number) => void
}

export const NotificationsContext = createContext<NotificationsState | null>(null)

export function useNotifications(): NotificationsState {
  const state = useContext(NotificationsContext)
  if (!state) {
    throw new Error('useNotifications se koristi samo unutar NotificationsProvider-a')
  }
  return state
}
