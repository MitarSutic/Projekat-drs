import { useCallback, useEffect, useState } from 'react'
import { errorMessage } from '../../api/client'
import { fetchHealth } from '../../api/health'
import { useSocketStatus } from '../../socket/useSocketStatus'
import type { Health } from '../../types'

function Status({ name, ok }: { name: string; ok: boolean }) {
  return (
    <li>
      <span>{name}</span>
      <strong className={ok ? 'ok' : 'bad'}>{ok ? 'radi' : 'ne radi'}</strong>
    </li>
  )
}

/** Privremena početna stranica: pokazuje da li su svi delovi sistema povezani. */
export default function HomePage() {
  const [health, setHealth] = useState<Health | null>(null)
  const [error, setError] = useState<string | null>(null)
  const socketConnected = useSocketStatus()

  const check = useCallback(() => {
    fetchHealth()
      .then((result) => {
        setHealth(result)
        setError(null)
      })
      .catch((reason: unknown) => {
        setHealth(null)
        setError(errorMessage(reason))
      })
  }, [])

  useEffect(check, [check])

  return (
    <section>
      <h1>Stanje sistema</h1>
      {error && <p className="bad">{error}</p>}
      {!error && !health && <p className="muted">Provera u toku…</p>}
      <ul className="status">
        <Status name="Engine (REST)" ok={health !== null} />
        <Status name="Baza podataka" ok={health?.services.database === 'ok'} />
        <Status name="Redis" ok={health?.services.redis === 'ok'} />
        <Status name="WebSocket" ok={socketConnected} />
      </ul>
      <button type="button" onClick={check}>
        Proveri ponovo
      </button>
    </section>
  )
}
