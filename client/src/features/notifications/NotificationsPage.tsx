import { useEffect, useState } from 'react'
import { Link } from 'react-router'
import { readApiError } from '../../api/auth'
import { NOTIFICATION_LABELS, type AppNotification } from '../../api/notifications'
import { useNotifications } from './context'
import './notifications.css'

function formatTime(value: string | null): string {
  return value ? new Date(value).toLocaleString('sr-Latn-RS', { dateStyle: 'medium', timeStyle: 'short' }) : ''
}

function NotificationItem({ notification }: { notification: AppNotification }) {
  const { markRead } = useNotifications()
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)

  async function read() {
    setBusy(true)
    setError(null)
    try {
      await markRead(notification.id)
    } catch (reason) {
      setError(readApiError(reason).message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <li className={notification.isRead ? 'notification' : 'notification notification-unread'}>
      <p className="muted">
        {NOTIFICATION_LABELS[notification.type]} · {formatTime(notification.createdAt)}
        {!notification.isRead && <span className="notification-new">novo</span>}
      </p>
      <p>{notification.message}</p>
      <div className="notification-actions">
        {notification.trailId !== null && (
          <Link
            to={`/staze/${notification.trailId}`}
            onClick={() => {
              if (!notification.isRead) void read()
            }}
          >
            Otvori stazu
          </Link>
        )}
        {!notification.isRead && (
          <button type="button" disabled={busy} onClick={() => void read()}>
            Označi kao pročitano
          </button>
        )}
      </div>
      {error && <p className="bad">{error}</p>}
    </li>
  )
}

/** Sva obaveštenja; nova stižu uživo dok je stranica otvorena. */
export default function NotificationsPage() {
  const { notifications, unreadCount, error, reload } = useNotifications()

  useEffect(() => {
    void reload()
  }, [reload])

  return (
    <section>
      <h1>Obaveštenja</h1>
      {error && <p className="bad">{error}</p>}
      {!notifications && !error && <p className="muted">Učitavanje obaveštenja…</p>}
      {notifications?.length === 0 && (
        <p>Nemate obaveštenja. Stižu o novim prelascima i nevremenu na stazama koje pratite.</p>
      )}
      {notifications && notifications.length > 0 && <p className="muted">Nepročitanih: {unreadCount}</p>}
      <ul className="notification-list">
        {notifications?.map((notification) => (
          <NotificationItem key={notification.id} notification={notification} />
        ))}
      </ul>
    </section>
  )
}
