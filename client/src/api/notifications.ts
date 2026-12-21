/** Obaveštenja korisnika i događaji koji stižu uživo. */
import { api } from './client'

/** Vrednosti moraju da se poklapaju sa NotificationType u engine/app/models/enums.py. */
export type NotificationType = 'NEW_HIKE' | 'STORM'

export const NOTIFICATION_LABELS: Record<NotificationType, string> = {
  NEW_HIKE: 'Nov prelazak',
  STORM: 'Upozorenje o nevremenu',
}

export interface AppNotification {
  id: number
  type: NotificationType
  message: string
  trailId: number | null
  isRead: boolean
  createdAt: string | null
}

export interface NotificationList {
  notifications: AppNotification[]
  unreadCount: number
}

/** Pratiocima staze kad neko zabeleži prelazak; podaci su AppNotification. */
export const NEW_HIKE_EVENT = 'hike:new'

/** Pratiocima staze kad se očekuje nevreme; šalje ga worker (engine/app/services/storm.py). */
export const STORM_ALERT_EVENT = 'storm:alert'

export interface StormAlert {
  notification_id: number
  trail_id: number
  trail_name: string
  message: string
}

export async function listNotifications(): Promise<NotificationList> {
  const response = await api.get<NotificationList>('/notifications')
  return response.data
}

export async function markNotificationRead(id: number): Promise<void> {
  await api.patch(`/notifications/${id}/read`)
}
