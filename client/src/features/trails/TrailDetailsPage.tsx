import { useEffect, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router'
import { readApiError } from '../../api/auth'
import {
  DIFFICULTY_LABELS,
  FLAG_LABELS,
  SEASON_LABELS,
  START_TIME_LABELS,
  TRAIL_TYPE_LABELS,
  deleteTrail,
  formatDuration,
  formatRating,
  getTrail,
  type Trail,
  type TrailFlag,
} from '../../api/trails'
import { imageUrl } from '../../api/users'
import { useAuth } from '../../auth/context'
import TrailHikes from '../hikes/TrailHikes'
import FavoriteButton from '../interactions/FavoriteButton'
import FollowButton from '../interactions/FollowButton'
import RatingStars from '../interactions/RatingStars'
import TrailComments from '../interactions/TrailComments'
import WeatherPanel from './WeatherPanel'
import './trails.css'

export default function TrailDetailsPage() {
  const { trailId } = useParams()
  const id = Number(trailId)
  const { user } = useAuth()
  const navigate = useNavigate()
  const [trail, setTrail] = useState<Trail | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [confirmDelete, setConfirmDelete] = useState(false)
  const [deleting, setDeleting] = useState(false)

  useEffect(() => {
    let active = true
    setTrail(null)
    setError(null)
    getTrail(id)
      .then((loaded) => active && setTrail(loaded))
      .catch((err: unknown) => active && setError(readApiError(err).message))
    return () => {
      active = false
    }
  }, [id])

  async function remove() {
    setDeleting(true)
    try {
      await deleteTrail(id)
      navigate('/staze', { replace: true })
    } catch (err) {
      setError(readApiError(err).message)
      setDeleting(false)
    }
  }

  if (error && !trail) return <p className="bad">{error}</p>
  if (!trail) return <p className="muted">Učitavanje staze…</p>

  const isOwner = user?.id === trail.author?.id
  // odgovor može da stigne i pošto korisnik otvori drugu stazu, pa se proverava id
  const updateTrail = (changes: Partial<Trail>, me: Partial<Trail['me']>) =>
    setTrail((current) =>
      current?.id === trail.id ? { ...current, ...changes, me: { ...current.me, ...me } } : current,
    )
  const flags = (Object.keys(FLAG_LABELS) as TrailFlag[]).filter((flag) => trail[flag])

  return (
    <article className="trail-details">
      <p>
        <Link to="/staze">← Sve staze</Link>
      </p>
      <div className="page-title">
        <div>
          <h1>{trail.name}</h1>
          <p className="muted">
            {trail.massif} · {TRAIL_TYPE_LABELS[trail.trailType]} ·{' '}
            <span className={`difficulty difficulty-${trail.difficulty.toLowerCase()}`}>
              {DIFFICULTY_LABELS[trail.difficulty]}
            </span>
            {trail.author && (
              <>
                {' · autor '}
                <Link to={`/autori/${trail.author.id}`}>
                  {trail.author.firstName} {trail.author.lastName}
                </Link>
              </>
            )}
          </p>
          <p>
            {formatRating(trail.ratingAvg, trail.ratingCount)} · ♥ {trail.favoriteCount} u omiljenim
          </p>
          {!isOwner && (
            <RatingStars
              trailId={trail.id}
              rating={trail.me.rating}
              onRated={({ rating, ...stats }) => updateTrail(stats, { rating })}
            />
          )}
          <div className="trail-interactions">
            <FavoriteButton
              trailId={trail.id}
              favorite={trail.me.favorite}
              onChanged={({ favorite, favoriteCount }) => updateTrail({ favoriteCount }, { favorite })}
            />
            <FollowButton trailId={trail.id} initialFollowing={trail.me.following} />
          </div>
        </div>
        {isOwner && (
          <div className="owner-actions">
            <Link className="button-link" to={`/staze/${trail.id}/izmena`}>
              Izmeni
            </Link>
            {confirmDelete ? (
              <>
                <button type="button" className="danger" disabled={deleting} onClick={() => void remove()}>
                  {deleting ? 'Brisanje…' : 'Da, obriši'}
                </button>
                <button type="button" onClick={() => setConfirmDelete(false)}>
                  Odustani
                </button>
              </>
            ) : (
              <button type="button" className="danger" onClick={() => setConfirmDelete(true)}>
                Obriši
              </button>
            )}
          </div>
        )}
      </div>
      {error && <p className="bad">{error}</p>}

      {trail.imageId && <img className="trail-image" src={imageUrl(trail.imageId)} alt={trail.name} />}

      <dl className="trail-facts">
        <div>
          <dt>Dužina</dt>
          <dd>{trail.lengthKm} km</dd>
        </div>
        <div>
          <dt>Ukupan uspon</dt>
          <dd>{trail.ascentM} m</dd>
        </div>
        <div>
          <dt>Najviša tačka</dt>
          <dd>
            {trail.highestPointM} m ({trail.summitLat.toFixed(4)}, {trail.summitLon.toFixed(4)})
          </dd>
        </div>
        <div>
          <dt>Procenjeno trajanje</dt>
          <dd>{formatDuration(trail.durationMinutes)}</dd>
        </div>
        <div>
          <dt>Sezona</dt>
          <dd>{SEASON_LABELS[trail.season]}</dd>
        </div>
        <div>
          <dt>Polazak</dt>
          <dd>{START_TIME_LABELS[trail.startTime]}</dd>
        </div>
        <div>
          <dt>Veličina grupe</dt>
          <dd>do {trail.groupSize} osoba</dd>
        </div>
      </dl>

      {flags.length > 0 && (
        <ul className="trail-flags">
          {flags.map((flag) => (
            <li key={flag}>✓ {FLAG_LABELS[flag]}</li>
          ))}
        </ul>
      )}

      <section className="trail-section">
        <h2>Potrebna oprema</h2>
        <p className="pre-line">{trail.equipment}</p>
      </section>

      <section className="trail-section">
        <h2>Opis rute po deonicama</h2>
        <ol className="trail-steps">
          {trail.steps.map((step, index) => (
            <li key={index} className="pre-line">
              {step}
            </li>
          ))}
        </ol>
      </section>

      <WeatherPanel trailId={trail.id} />

      <TrailHikes trailId={trail.id} />
      <TrailComments trailId={trail.id} />
    </article>
  )
}
