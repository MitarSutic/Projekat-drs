import { useEffect, useState } from 'react'
import { Link } from 'react-router'
import { readApiError } from '../../api/auth'
import {
  WEATHER_LABELS,
  deleteHike,
  formatDate,
  formatHikeDuration,
  listMyHikes,
  updateHike,
  type Hike,
} from '../../api/hikes'
import { imageUrl } from '../../api/users'
import HikeForm from './HikeForm'
import './hikes.css'

/** Moj dnevnik: pregled, izmena i brisanje mojih prelazaka. */
export default function MyHikesPage() {
  const [hikes, setHikes] = useState<Hike[] | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [message, setMessage] = useState<{ ok: boolean; text: string } | null>(null)
  const [editing, setEditing] = useState<number | null>(null)
  const [confirmDelete, setConfirmDelete] = useState<number | null>(null)
  const [deleting, setDeleting] = useState(false)

  useEffect(() => {
    let active = true
    listMyHikes()
      .then((loaded) => active && setHikes(loaded))
      .catch((reason: unknown) => active && setError(readApiError(reason).message))
    return () => {
      active = false
    }
  }, [])

  function saved(updated: Hike, warning: string | null) {
    setHikes((current) => current?.map((hike) => (hike.id === updated.id ? updated : hike)) ?? null)
    setEditing(null)
    setMessage(warning ? { ok: false, text: warning } : { ok: true, text: 'Izmene su sačuvane.' })
  }

  async function remove(id: number) {
    setDeleting(true)
    setMessage(null)
    try {
      await deleteHike(id)
      setHikes((current) => current?.filter((hike) => hike.id !== id) ?? null)
      setMessage({ ok: true, text: 'Zapis je obrisan.' })
    } catch (reason) {
      setMessage({ ok: false, text: readApiError(reason).message })
    } finally {
      setDeleting(false)
      setConfirmDelete(null)
    }
  }

  if (error) return <p className="bad">{error}</p>
  if (!hikes) return <p className="muted">Učitavanje dnevnika…</p>

  return (
    <section className="my-hikes">
      <h1>Moj dnevnik</h1>
      <p className="muted">Nov prelazak beležite na stranici staze.</p>
      {message && <p className={message.ok ? 'ok' : 'bad'}>{message.text}</p>}

      {hikes.length === 0 && <p>Još niste zabeležili nijedan prelazak.</p>}

      <ul className="hike-list">
        {hikes.map((hike) => (
          <li key={hike.id} className="hike-card">
            <div className="hike-card-main">
              {hike.imageId && (
                <a href={imageUrl(hike.imageId)} target="_blank" rel="noreferrer">
                  <img className="hike-thumb" src={imageUrl(hike.imageId)} alt="Slika sa staze" />
                </a>
              )}
              <div>
                <h2>
                  {hike.trail ? <Link to={`/staze/${hike.trail.id}`}>{hike.trail.name}</Link> : 'Staza'}
                </h2>
                <p className="muted">
                  {hike.trail?.massif} · {formatDate(hike.hikedOn)}
                </p>
                <p>
                  {formatHikeDuration(hike.durationMinutes)} · {hike.distanceKm} km · {WEATHER_LABELS[hike.weather]}
                </p>
              </div>
            </div>

            {editing === hike.id ? (
              <HikeForm
                initial={hike}
                submitLabel="Sačuvaj izmene"
                save={(input) => updateHike(hike.id, input)}
                onSaved={saved}
                onCancel={() => setEditing(null)}
              />
            ) : (
              <div className="hike-actions">
                <button type="button" onClick={() => { setEditing(hike.id); setConfirmDelete(null); setMessage(null) }}>
                  Izmeni
                </button>
                {confirmDelete === hike.id ? (
                  <>
                    <button type="button" className="danger" disabled={deleting} onClick={() => void remove(hike.id)}>
                      {deleting ? 'Brisanje…' : 'Da, obriši'}
                    </button>
                    <button type="button" disabled={deleting} onClick={() => setConfirmDelete(null)}>
                      Odustani
                    </button>
                  </>
                ) : (
                  <button type="button" onClick={() => setConfirmDelete(hike.id)}>
                    Obriši
                  </button>
                )}
              </div>
            )}
          </li>
        ))}
      </ul>
    </section>
  )
}
