import { useEffect, useState } from 'react'
import { readApiError } from '../../api/auth'
import { followTrail, unfollowTrail } from '../../api/interactions'
import './interactions.css'

interface Props {
  trailId: number
  /** Početno stanje (na stranici staze: trail.me.following). */
  initialFollowing: boolean
}

/** Prati stazu ili prestani da je pratiš. */
export default function FollowButton({ trailId, initialFollowing }: Props) {
  const [following, setFollowing] = useState(initialFollowing)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => setFollowing(initialFollowing), [initialFollowing])

  async function toggle() {
    setBusy(true)
    setError(null)
    try {
      setFollowing(following ? await unfollowTrail(trailId) : await followTrail(trailId))
    } catch (reason) {
      setError(readApiError(reason).message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="follow">
      {following && <span className="ok">✓ Pratite ovu stazu</span>}
      <button
        type="button"
        className={following ? 'follow-stop' : 'follow-button'}
        disabled={busy}
        title="Pratioci dobijaju obaveštenja o ovoj stazi."
        onClick={() => void toggle()}
      >
        {following ? 'Prestani da pratiš' : 'Prati stazu'}
      </button>
      {error && <span className="bad">{error}</span>}
    </div>
  )
}
