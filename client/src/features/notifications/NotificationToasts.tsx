import { useEffect } from 'react'
import { Link } from 'react-router'
import { NOTIFICATION_LABELS } from '../../api/notifications'
import { useNotifications, type Toast } from './context'
import './notifications.css'

const VISIBLE_MS = 10_000

function ToastCard({ toast }: { toast: Toast }) {
  const { closeToast, markRead } = useNotifications()

  useEffect(() => {
    const timer = setTimeout(() => closeToast(toast.id), VISIBLE_MS)
    return () => clearTimeout(timer)
  }, [toast.id, closeToast])

  function open() {
    closeToast(toast.id)
    markRead(toast.id).catch(() => undefined) // staza se otvara i ako ovo ne uspe
  }

  return (
    <div className={toast.type === 'STORM' ? 'toast toast-storm' : 'toast'}>
      <div>
        <strong>{NOTIFICATION_LABELS[toast.type]}</strong>
        <p>{toast.message}</p>
        {toast.trailId !== null && (
          <Link to={`/staze/${toast.trailId}`} onClick={open}>
            Otvori stazu
          </Link>
        )}
      </div>
      <button type="button" aria-label="Zatvori" onClick={() => closeToast(toast.id)}>
        ×
      </button>
    </div>
  )
}

/** Poruke koje stižu uživo; prikazuju se na svakoj stranici. */
export default function NotificationToasts() {
  const { toasts } = useNotifications()

  return (
    <div className="toasts" role="status">
      {toasts.map((toast) => (
        <ToastCard key={toast.id} toast={toast} />
      ))}
    </div>
  )
}
