import { useEffect, useState } from 'react'
import { Link } from 'react-router'
import { readApiError } from '../../api/auth'
import {
  DIFFICULTY_LABELS,
  TRAIL_TYPE_LABELS,
  formatRating,
  listMassifs,
  listTrails,
  popularTrails,
  topAuthors,
  type Difficulty,
  type TopAuthor,
  type TrailPage,
  type TrailQuery,
  type TrailSort,
  type TrailSummary,
  type TrailType,
} from '../../api/trails'
import { useAuth } from '../../auth/context'
import TrailCard from './TrailCard'
import './trails.css'

const PER_PAGE = 10

const SORT_LABELS: Record<TrailSort, string> = {
  newest: 'Najnovije',
  rating: 'Najbolje ocenjene',
  length: 'Najkraće',
  name: 'Po nazivu',
}

const EMPTY_FILTERS: TrailQuery = { q: '', massif: '', difficulty: '', trailType: '', sort: 'newest' }

export default function TrailListPage() {
  const { user } = useAuth()
  const [filters, setFilters] = useState<TrailQuery>(EMPTY_FILTERS)
  const [applied, setApplied] = useState<TrailQuery>(EMPTY_FILTERS)
  const [page, setPage] = useState(1)
  const [result, setResult] = useState<TrailPage | null>(null)
  const [error, setError] = useState<string | null>(null)

  const [massifs, setMassifs] = useState<string[]>([])
  const [popular, setPopular] = useState<TrailSummary[] | null>(null)
  const [authors, setAuthors] = useState<TopAuthor[] | null>(null)

  useEffect(() => {
    let active = true
    setError(null)
    listTrails({ ...applied, page, perPage: PER_PAGE })
      .then((loaded) => active && setResult(loaded))
      .catch((err: unknown) => active && setError(readApiError(err).message))
    return () => {
      active = false
    }
  }, [applied, page])

  // bočne liste se učitavaju odvojeno: greška u njima ne kvari glavnu listu
  useEffect(() => {
    listMassifs().then(setMassifs).catch(() => setMassifs([]))
    popularTrails().then(setPopular).catch(() => setPopular([]))
    topAuthors().then(setAuthors).catch(() => setAuthors([]))
  }, [])

  function search() {
    setPage(1)
    setApplied({ ...filters, q: filters.q?.trim() })
  }

  const pages = result ? Math.max(1, Math.ceil(result.total / PER_PAGE)) : 1
  const set = (name: keyof TrailQuery) => (event: { target: { value: string } }) =>
    setFilters((current) => ({ ...current, [name]: event.target.value }))

  return (
    <section className="trails-page">
      <div className="page-title">
        <h1>Staze</h1>
        {user?.role === 'AUTHOR' && (
          <Link className="button-link" to="/staze/nova">
            + Nova staza
          </Link>
        )}
      </div>

      <form
        className="trail-filters"
        onSubmit={(event) => {
          event.preventDefault()
          search()
        }}
      >
        <input type="search" placeholder="Naziv staze…" value={filters.q} onChange={set('q')} maxLength={100} />
        <select value={filters.massif} onChange={set('massif')} aria-label="Planinski masiv">
          <option value="">Svi masivi</option>
          {massifs.map((massif) => (
            <option key={massif}>{massif}</option>
          ))}
        </select>
        <select value={filters.difficulty} onChange={set('difficulty')} aria-label="Težina">
          <option value="">Sve težine</option>
          {(Object.keys(DIFFICULTY_LABELS) as Difficulty[]).map((key) => (
            <option key={key} value={key}>
              {DIFFICULTY_LABELS[key]}
            </option>
          ))}
        </select>
        <select value={filters.trailType} onChange={set('trailType')} aria-label="Tip staze">
          <option value="">Svi tipovi</option>
          {(Object.keys(TRAIL_TYPE_LABELS) as TrailType[]).map((key) => (
            <option key={key} value={key}>
              {TRAIL_TYPE_LABELS[key]}
            </option>
          ))}
        </select>
        <select value={filters.sort} onChange={set('sort')} aria-label="Sortiranje">
          {(Object.keys(SORT_LABELS) as TrailSort[]).map((key) => (
            <option key={key} value={key}>
              {SORT_LABELS[key]}
            </option>
          ))}
        </select>
        <button type="submit">Traži</button>
        <button
          type="button"
          onClick={() => {
            setFilters(EMPTY_FILTERS)
            setApplied(EMPTY_FILTERS)
            setPage(1)
          }}
        >
          Poništi
        </button>
      </form>

      <div className="trails-layout">
        <div>
          {error && <p className="bad">{error}</p>}
          {!result && !error && <p className="muted">Učitavanje staza…</p>}
          {result && result.trails.length === 0 && <p className="muted">Nema staza za zadate uslove.</p>}
          {result?.trails.map((trail) => <TrailCard key={trail.id} trail={trail} />)}
          {result && pages > 1 && (
            <div className="pager">
              <button type="button" disabled={page <= 1} onClick={() => setPage(page - 1)}>
                ← Prethodna
              </button>
              <span>
                Strana {page} od {pages}
              </span>
              <button type="button" disabled={page >= pages} onClick={() => setPage(page + 1)}>
                Sledeća →
              </button>
            </div>
          )}
        </div>

        <aside className="trails-aside">
          <h2>Najpopularnije</h2>
          {popular === null && <p className="muted">Učitavanje…</p>}
          {popular?.length === 0 && <p className="muted">Još nema podataka.</p>}
          <ol>
            {popular?.map((trail) => (
              <li key={trail.id}>
                <Link to={`/staze/${trail.id}`}>{trail.name}</Link>
                <small className="muted"> {formatRating(trail.ratingAvg, trail.ratingCount)}</small>
              </li>
            ))}
          </ol>

          <h2>Top autori</h2>
          {authors === null && <p className="muted">Učitavanje…</p>}
          {authors?.length === 0 && <p className="muted">Još nema ocenjenih autora.</p>}
          <ol>
            {authors?.map((author) => (
              <li key={author.id}>
                <Link to={`/autori/${author.id}`}>
                  {author.firstName} {author.lastName}
                </Link>
                <small className="muted">
                  {' '}
                  {author.ratingAvg.toFixed(1)} ★ · {author.trailCount} staza
                </small>
              </li>
            ))}
          </ol>
        </aside>
      </div>
    </section>
  )
}
