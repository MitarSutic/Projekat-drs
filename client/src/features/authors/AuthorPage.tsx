import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router'
import { readApiError } from '../../api/auth'
import { getAuthor, type AuthorProfile } from '../../api/trails'
import { imageUrl } from '../../api/users'
import TrailCard from '../trails/TrailCard'
import '../profile/profile.css'
import '../trails/trails.css'

function formatDate(value: string | null): string {
  return value ? new Date(value).toLocaleDateString('sr-Latn-RS') : '–'
}

export default function AuthorPage() {
  const { authorId } = useParams()
  const id = Number(authorId)
  const [author, setAuthor] = useState<AuthorProfile | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    let active = true
    setAuthor(null)
    setError(null)
    getAuthor(id)
      .then((loaded) => active && setAuthor(loaded))
      .catch((err: unknown) => active && setError(readApiError(err).message))
    return () => {
      active = false
    }
  }, [id])

  if (error) return <p className="bad">{error}</p>
  if (!author) return <p className="muted">Učitavanje profila autora…</p>

  const initials = `${author.firstName[0] ?? ''}${author.lastName[0] ?? ''}`.toUpperCase()

  return (
    <section>
      <div className="profile-header">
        {author.avatarImageId ? (
          <img className="avatar" src={imageUrl(author.avatarImageId)} alt="Slika autora" />
        ) : (
          <div className="avatar avatar-empty">{initials}</div>
        )}
        <div>
          <h1>
            {author.firstName} {author.lastName}
          </h1>
          <p className="muted">
            {author.country} · na platformi od {formatDate(author.joinedAt)}
          </p>
        </div>
      </div>

      <dl className="trail-facts author-stats">
        <div>
          <dt>Objavljenih staza</dt>
          <dd>{author.trailCount}</dd>
        </div>
        <div>
          <dt>Prosečna ocena</dt>
          <dd>{author.ratingAvg === null ? 'bez ocena' : `${author.ratingAvg.toFixed(2)} ★ (${author.ratingCount})`}</dd>
        </div>
        <div>
          <dt>Najviši osvojeni vrh</dt>
          <dd>
            {author.highestSummit ? (
              <>
                {author.highestSummit.highestPointM} m,{' '}
                <Link to={`/staze/${author.highestSummit.trailId}`}>{author.highestSummit.trailName}</Link>
              </>
            ) : (
              'još nema zabeleženih prelazaka'
            )}
          </dd>
        </div>
      </dl>

      <h2>Staze autora</h2>
      {author.trails.length === 0 && <p className="muted">Autor još nije objavio nijednu stazu.</p>}
      {author.trails.map((trail) => (
        <TrailCard key={trail.id} trail={trail} showAuthor={false} />
      ))}
    </section>
  )
}
