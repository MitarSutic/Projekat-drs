import { Link } from 'react-router'
import { imageUrl } from '../../api/users'
import {
  DIFFICULTY_LABELS,
  TRAIL_TYPE_LABELS,
  formatDuration,
  formatRating,
  type TrailSummary,
} from '../../api/trails'

/** Kartica staze u listama (sve staze, profil autora, omiljene...). */
export default function TrailCard({ trail, showAuthor = true }: { trail: TrailSummary; showAuthor?: boolean }) {
  return (
    <article className="trail-card">
      {trail.imageId ? (
        <img src={imageUrl(trail.imageId)} alt="" loading="lazy" />
      ) : (
        <div className="trail-card-noimage">⛰</div>
      )}
      <div className="trail-card-body">
        <h3>
          <Link to={`/staze/${trail.id}`}>{trail.name}</Link>
        </h3>
        <p className="muted">
          {trail.massif} · {TRAIL_TYPE_LABELS[trail.trailType]} ·{' '}
          <span className={`difficulty difficulty-${trail.difficulty.toLowerCase()}`}>
            {DIFFICULTY_LABELS[trail.difficulty]}
          </span>
        </p>
        <p>
          {trail.lengthKm} km · ↑ {trail.ascentM} m · vrh {trail.highestPointM} m · {formatDuration(trail.durationMinutes)}
        </p>
        <p className="muted">
          {formatRating(trail.ratingAvg, trail.ratingCount)} · ♥ {trail.favoriteCount}
          {showAuthor && trail.author && (
            <>
              {' · '}
              <Link to={`/autori/${trail.author.id}`}>
                {trail.author.firstName} {trail.author.lastName}
              </Link>
            </>
          )}
        </p>
      </div>
    </article>
  )
}
