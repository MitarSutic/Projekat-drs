import { useState } from 'react'
import { readApiError } from '../../api/auth'
import { MAX_RATING, rateTrail, type RatingResult } from '../../api/interactions'
import './interactions.css'

interface Props {
  trailId: number
  /** Moja ocena (na stranici staze: trail.me.rating) ili null ako još nisam ocenio. */
  rating: number | null
  onRated: (result: RatingResult) => void
}

const VALUES = Array.from({ length: MAX_RATING }, (_, index) => index + 1)

/** Ocena staze zvezdicama. Klik upisuje ocenu ili menja postojeću. */
export default function RatingStars({ trailId, rating, onRated }: Props) {
  const [hovered, setHovered] = useState<number | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)

  async function rate(value: number) {
    setBusy(true)
    setError(null)
    try {
      onRated(await rateTrail(trailId, value))
    } catch (reason) {
      setError(readApiError(reason).message)
    } finally {
      setBusy(false)
    }
  }

  const shown = hovered ?? rating ?? 0

  return (
    <div className="rating" role="group" aria-label="Ocena staze">
      <span className="rating-stars" onMouseLeave={() => setHovered(null)}>
        {VALUES.map((value) => (
          <button
            key={value}
            type="button"
            className={value <= shown ? 'star star-on' : 'star'}
            disabled={busy}
            aria-label={`Oceni sa ${value}`}
            aria-pressed={rating === value}
            onMouseEnter={() => setHovered(value)}
            onClick={() => void rate(value)}
          >
            ★
          </button>
        ))}
      </span>
      <span className="muted">{rating === null ? 'Ocenite stazu' : `Vaša ocena: ${rating}`}</span>
      {error && <span className="bad">{error}</span>}
    </div>
  )
}
