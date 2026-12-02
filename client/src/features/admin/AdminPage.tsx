import { useCallback, useEffect, useState } from 'react'
import { deleteUser, getStats, listUsers, type AdminStats } from '../../api/admin'
import { readApiError } from '../../api/auth'
import {
  NEW_REQUEST_EVENT,
  approveRoleRequest,
  listRoleRequests,
  rejectRoleRequest,
  type RoleRequest,
} from '../../api/roleRequests'
import type { Profile } from '../../api/users'
import { useAuth } from '../../auth/context'
import { socket } from '../../socket/socket'
import { ROLE_LABELS } from '../../types'
import './admin.css'

function formatDate(value: string | null): string {
  return value ? new Date(value).toLocaleString('sr-RS') : ''
}

/** Jedan zahtev na čekanju: odobravanje ili odbijanje sa razlogom. */
function RequestCard({ request, onDecided }: { request: RoleRequest; onDecided: (r: RoleRequest) => void }) {
  const [rejecting, setRejecting] = useState(false)
  const [reason, setReason] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  async function decide(approve: boolean) {
    if (!approve && !reason.trim()) {
      setError('Unesite razlog odbijanja.')
      return
    }
    setBusy(true)
    setError(null)
    try {
      onDecided(approve ? await approveRoleRequest(request.id) : await rejectRoleRequest(request.id, reason.trim()))
    } catch (failure) {
      setError(readApiError(failure).message)
      setBusy(false)
    }
  }

  return (
    <li className="request">
      <div>
        <strong>
          {request.user.firstName} {request.user.lastName}
        </strong>{' '}
        <span className="muted">{request.user.email}</span>
        <div className="muted small">Poslato: {formatDate(request.createdAt)}</div>
      </div>

      {rejecting ? (
        <div className="reject-form">
          <textarea
            rows={2}
            maxLength={500}
            placeholder="Razlog odbijanja (dobiće ga imejlom)"
            value={reason}
            onChange={(e) => setReason(e.target.value)}
          />
          <div className="actions">
            <button type="button" className="danger" disabled={busy} onClick={() => void decide(false)}>
              Odbij
            </button>
            <button type="button" disabled={busy} onClick={() => setRejecting(false)}>
              Odustani
            </button>
          </div>
        </div>
      ) : (
        <div className="actions">
          <button type="button" className="primary" disabled={busy} onClick={() => void decide(true)}>
            Odobri
          </button>
          <button type="button" disabled={busy} onClick={() => setRejecting(true)}>
            Odbij…
          </button>
        </div>
      )}
      {error && <p className="bad small">{error}</p>}
    </li>
  )
}

export default function AdminPage() {
  const { user: me } = useAuth()
  const [stats, setStats] = useState<AdminStats | null>(null)
  const [requests, setRequests] = useState<RoleRequest[]>([])
  const [users, setUsers] = useState<Profile[]>([])
  const [error, setError] = useState<string | null>(null)
  const [notice, setNotice] = useState<string | null>(null)
  const [confirmDelete, setConfirmDelete] = useState<number | null>(null)

  const refreshStats = useCallback(() => {
    getStats().then(setStats).catch(() => undefined)
  }, [])

  useEffect(() => {
    Promise.all([getStats(), listRoleRequests('PENDING'), listUsers()])
      .then(([loadedStats, loadedRequests, loadedUsers]) => {
        setStats(loadedStats)
        setRequests(loadedRequests)
        setUsers(loadedUsers)
      })
      .catch((failure: unknown) => setError(readApiError(failure).message))
  }, [])

  // novi zahtevi stižu uživo, bez osvežavanja stranice
  useEffect(() => {
    const onNewRequest = (request: RoleRequest) => {
      setRequests((current) => (current.some((r) => r.id === request.id) ? current : [request, ...current]))
      setNotice(`Nov zahtev za autora: ${request.user.firstName} ${request.user.lastName}`)
      refreshStats()
    }
    socket.on(NEW_REQUEST_EVENT, onNewRequest)
    socket.disconnect().connect() // ponovno povezivanje šalje trenutni token, pa server zna da je ovo admin
    return () => {
      socket.off(NEW_REQUEST_EVENT, onNewRequest)
      socket.disconnect()
    }
  }, [refreshStats])

  function onDecided(decided: RoleRequest) {
    setRequests((current) => current.filter((r) => r.id !== decided.id))
    if (decided.status === 'APPROVED') {
      setUsers((current) => current.map((u) => (u.id === decided.user.id ? { ...u, role: 'AUTHOR' as const } : u)))
    }
    refreshStats()
  }

  async function remove(id: number) {
    try {
      await deleteUser(id)
      setUsers((current) => current.filter((u) => u.id !== id))
      setRequests((current) => current.filter((r) => r.user.id !== id))
      refreshStats()
    } catch (failure) {
      setError(readApiError(failure).message)
    } finally {
      setConfirmDelete(null)
    }
  }

  return (
    <section className="admin">
      <h1>Administracija</h1>
      {error && <p className="bad">{error}</p>}

      {stats && (
        <div className="stats">
          <div><strong>{stats.users.total}</strong>korisnika</div>
          <div><strong>{stats.users.hikers}</strong>planinara</div>
          <div><strong>{stats.users.authors}</strong>autora</div>
          <div><strong>{stats.pendingRoleRequests}</strong>zahteva na čekanju</div>
          <div><strong>{stats.trails}</strong>staza</div>
          <div><strong>{stats.hikes}</strong>prelazaka</div>
        </div>
      )}

      <h2>Zahtevi za ulogu autora</h2>
      {notice && (
        <p className="notice">
          {notice}{' '}
          <button type="button" className="link" onClick={() => setNotice(null)}>
            ×
          </button>
        </p>
      )}
      {requests.length === 0 ? (
        <p className="muted">Nema zahteva na čekanju.</p>
      ) : (
        <ul className="requests">
          {requests.map((request) => (
            <RequestCard key={request.id} request={request} onDecided={onDecided} />
          ))}
        </ul>
      )}

      <h2>Korisnici</h2>
      <table className="users">
        <thead>
          <tr>
            <th>Ime i prezime</th>
            <th>Email</th>
            <th>Uloga</th>
            <th>Član od</th>
            <th />
          </tr>
        </thead>
        <tbody>
          {users.map((u) => (
            <tr key={u.id}>
              <td>
                {u.firstName} {u.lastName}
              </td>
              <td>{u.email}</td>
              <td>{ROLE_LABELS[u.role]}</td>
              <td>{u.createdAt ? new Date(u.createdAt).toLocaleDateString('sr-RS') : ''}</td>
              <td className="actions">
                {u.id === me?.id ? (
                  <span className="muted small">vi</span>
                ) : confirmDelete === u.id ? (
                  <>
                    <button type="button" className="danger" onClick={() => void remove(u.id)}>
                      Potvrdi brisanje
                    </button>
                    <button type="button" onClick={() => setConfirmDelete(null)}>
                      Odustani
                    </button>
                  </>
                ) : (
                  <button type="button" onClick={() => setConfirmDelete(u.id)}>
                    Obriši
                  </button>
                )}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  )
}
