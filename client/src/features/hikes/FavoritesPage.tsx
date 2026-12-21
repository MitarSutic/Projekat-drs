import { useEffect, useState } from 'react'
import { Link } from 'react-router'
import { readApiError } from '../../api/auth'
import { listFavorites } from '../../api/interactions'
import type { TrailSummary } from '../../api/trails'
import FavoriteButton from '../interactions/FavoriteButton'
import TrailCard from '../trails/TrailCard'
import '../trails/trails.css'

/** Moje omiljene staze, poslednje dodate prve. */
export default function FavoritesPage() {
  const [trails, setTrails] = useState<TrailSummary[] | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    let active = true
    listFavorites()
      .then((loaded) => active && setTrails(loaded))
      .catch((reason: unknown) => active && setError(readApiError(reason).message))
    return () => {
      active = false
    }
  }, [])

  if (error) return <p className="bad">{error}</p>
  if (!trails) return <p className="muted">Učitavanje omiljenih staza…</p>

  return (
    <section>
      <h1>Omiljene staze</h1>
      {trails.length === 0 && (
        <p>
          Još nemate omiljene staze. Dodajte ih na stranici staze, iz <Link to="/staze">liste staza</Link>.
        </p>
      )}
      <ul className="favorite-list">
        {trails.map((trail) => (
          <li key={trail.id}>
            <TrailCard trail={trail} />
            <FavoriteButton
              trailId={trail.id}
              favorite
              onChanged={() => setTrails((current) => current?.filter((t) => t.id !== trail.id) ?? null)}
            />
          </li>
        ))}
      </ul>
    </section>
  )
}
