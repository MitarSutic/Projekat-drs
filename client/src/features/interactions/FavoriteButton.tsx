import { useState } from 'react'
import { readApiError } from '../../api/auth'
import { addFavorite, removeFavorite, type FavoriteResult } from '../../api/interactions'
import './interactions.css'

interface Props {
  trailId: number
  /** Da li je staza među mojim omiljenim (na stranici staze: trail.me.favorite). */
  favorite: boolean
  onChanged: (result: FavoriteResult) => void
}

/** Dodaje stazu u omiljene ili je uklanja. */
export default function FavoriteButton({ trailId, favorite, onChanged }: Props) {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)

  async function toggle() {
    setBusy(true)
    setError(null)
    try {
      onChanged(favorite ? await removeFavorite(trailId) : await addFavorite(trailId))
    } catch (reason) {
      setError(readApiError(reason).message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="favorite">
      <button type="button" className="favorite-button" disabled={busy} onClick={() => void toggle()}>
        {favorite ? '♥ Ukloni iz omiljenih' : '♡ Dodaj u omiljene'}
      </button>
      {error && <span className="bad">{error}</span>}
    </div>
  )
}
