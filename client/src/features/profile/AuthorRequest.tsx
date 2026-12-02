import { useEffect, useState } from 'react'
import { readApiError } from '../../api/auth'
import { STATUS_LABELS, getMyRoleRequest, sendRoleRequest, type RoleRequest } from '../../api/roleRequests'
import type { Role } from '../../types'

/** Deo profila: planinar traži ulogu autora i vidi stanje poslednjeg zahteva. */
export default function AuthorRequest({ role }: { role: Role }) {
  const [request, setRequest] = useState<RoleRequest | null>(null)
  const [loaded, setLoaded] = useState(false)
  const [message, setMessage] = useState<string | null>(null)
  const [sending, setSending] = useState(false)

  useEffect(() => {
    let active = true
    getMyRoleRequest()
      .then((latest) => active && setRequest(latest))
      .catch(() => undefined) // bez ovog dela profil i dalje radi
      .finally(() => active && setLoaded(true))
    return () => {
      active = false
    }
  }, [role])

  if (role === 'ADMIN' || !loaded) return null

  async function send() {
    setSending(true)
    setMessage(null)
    try {
      setRequest(await sendRoleRequest())
    } catch (error) {
      setMessage(readApiError(error).message)
    } finally {
      setSending(false)
    }
  }

  const pending = request?.status === 'PENDING'

  return (
    <section className="auth-card wide author-request">
      <h2>Uloga autora</h2>
      {role === 'AUTHOR' ? (
        <p>Vi ste autor i možete da dodajete svoje staze.</p>
      ) : (
        <>
          <p className="muted">Autori mogu da dodaju, menjaju i brišu svoje staze. O zahtevu odlučuje administrator, a odluka stiže imejlom.</p>
          {request && (
            <p>
              Poslednji zahtev: <strong>{STATUS_LABELS[request.status]}</strong>
              {request.status === 'REJECTED' && request.rejectionReason && ` (razlog: ${request.rejectionReason})`}
            </p>
          )}
          {message && <p className="bad">{message}</p>}
          {!pending && (
            <button type="button" className="primary" disabled={sending} onClick={() => void send()}>
              {sending ? 'Slanje…' : request ? 'Pošalji nov zahtev' : 'Postani autor'}
            </button>
          )}
        </>
      )}
    </section>
  )
}
