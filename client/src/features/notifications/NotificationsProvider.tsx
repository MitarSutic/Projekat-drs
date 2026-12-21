import { useCallback, useEffect, useMemo, useRef, useState, type ReactNode } from 'react'
import { readApiError } from '../../api/auth'
import {
  NEW_HIKE_EVENT,
  STORM_ALERT_EVENT,
  listNotifications,
  markNotificationRead,
  type AppNotification,
  type NotificationList,
  type StormAlert,
} from '../../api/notifications'
import { useAuth } from '../../auth/context'
import { useSocketEvent } from '../../socket/useSocketEvent'
import { useSocketStatus } from '../../socket/useSocketStatus'
import { NotificationsContext, type NotificationsState, type Toast } from './context'

const MAX_TOASTS = 4

/**
 * Obaveštenja prijavljenog korisnika za celu aplikaciju: lista, broj nepročitanih i iskačuće poruke.
 *
 * Događaj uživo prikazuje poruku i pokreće ponovno učitavanje, pa lista i broj nepročitanih
 * uvek dolaze sa servera. Učitava se i pri svakom povezivanju, jer su poruke mogle da
 * stignu dok veze nije bilo.
 */
export function NotificationsProvider({ children }: { children: ReactNode }) {
  const { user } = useAuth()
  const userId = user?.id ?? null
  const connected = useSocketStatus()
  const [list, setList] = useState<NotificationList | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [toasts, setToasts] = useState<Toast[]>([])
  const lastRequest = useRef(0) // važi samo odgovor na poslednji zahtev

  const reload = useCallback(async () => {
    const request = ++lastRequest.current
    try {
      const loaded = await listNotifications()
      if (request !== lastRequest.current) return
      setList(loaded)
      setError(null)
    } catch (reason) {
      if (request === lastRequest.current) setError(readApiError(reason).message)
    }
  }, [])

  // odjava ili drugi korisnik: ništa od prethodnog ne sme da ostane
  useEffect(
    () => () => {
      lastRequest.current++
      setList(null)
      setError(null)
      setToasts([])
    },
    [userId],
  )

  useEffect(() => {
    if (userId !== null) void reload()
  }, [userId, connected, reload])

  function receive(toast: Toast) {
    setToasts((current) => [toast, ...current.filter((t) => t.id !== toast.id)].slice(0, MAX_TOASTS))
    void reload()
  }

  useSocketEvent<AppNotification>(NEW_HIKE_EVENT, receive)
  useSocketEvent<StormAlert>(STORM_ALERT_EVENT, (alert) =>
    receive({ id: alert.notification_id, type: 'STORM', message: alert.message, trailId: alert.trail_id }),
  )

  const closeToast = useCallback((id: number) => {
    setToasts((current) => current.filter((toast) => toast.id !== id))
  }, [])

  const markRead = useCallback(
    async (id: number) => {
      await markNotificationRead(id)
      await reload()
    },
    [reload],
  )

  const value = useMemo<NotificationsState>(
    () => ({
      notifications: list?.notifications ?? null,
      unreadCount: list?.unreadCount ?? 0,
      error,
      toasts,
      reload,
      markRead,
      closeToast,
    }),
    [list, error, toasts, reload, markRead, closeToast],
  )

  return <NotificationsContext.Provider value={value}>{children}</NotificationsContext.Provider>
}
