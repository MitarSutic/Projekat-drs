import { useCallback, useEffect, useState } from 'react'
import { readApiError } from '../../api/auth'
import {
  WEATHER_LABELS,
  createHike,
  formatDate,
  formatHikeDuration,
  listTrailHikes,
  type Hike,
  type TrailHikeList,
} from '../../api/hikes'
import { imageUrl } from '../../api/users'
import HikeForm from './HikeForm'
import './hikes.css'

function personName(hike: Hike): string {
  return hike.user ? `${hike.user.firstName} ${hike.user.lastName}` : 'Obrisan korisnik'
}

/** Deo stranice staze: rekord, lista prelazaka i beleženje novog prelaska. */
export default function TrailHikes({ trailId }: { trailId: number }) {
  const [data, setData] = useState<TrailHikeList | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [adding, setAdding] = useState(false)
  const [message, setMessage] = useState<{ ok: boolean; text: string } | null>(null)

  const load = useCallback(() => {
    listTrailHikes(trailId)
      .then((loaded) => {
        setData(loaded)
        setError(null)
      })
      .catch((reason: unknown) => setError(readApiError(reason).message))
  }, [trailId])

  useEffect(load, [load])

  function saved(_hike: Hike, warning: string | null) {
    setAdding(false)
    setMessage(warning ? { ok: false, text: warning } : { ok: true, text: 'Prelazak je zabeležen.' })
    load()
  }

  const record = data?.record ?? null

  return (
    <section className="trail-section trail-hikes">
      <div className="hikes-header">
        <h2>Prelasci</h2>
        {!adding && (
          <button type="button" className="primary" onClick={() => { setAdding(true); setMessage(null) }}>
            Zabeleži prelazak
          </button>
        )}
      </div>

      {adding && (
        <HikeForm
          submitLabel="Sačuvaj prelazak"
          save={(input) => createHike(trailId, input)}
          onSaved={saved}
          onCancel={() => setAdding(false)}
        />
      )}
      {message && <p className={message.ok ? 'ok' : 'bad'}>{message.text}</p>}
      {error && <p className="bad">{error}</p>}
      {!data && !error && <p className="muted">Učitavanje prelazaka…</p>}

      {data && (
        <>
          <div className="hike-record">
            {record ? (
              <p>
                <strong>Rekord: {formatHikeDuration(record.durationMinutes)}</strong> · {personName(record)} ·{' '}
                {formatDate(record.hikedOn)} · {record.distanceKm} km
              </p>
            ) : (
              <p>Staza još nema rekord.</p>
            )}
            <p className="muted">
              U rekord ulaze prelasci od najmanje {data.recordMinDistanceKm} km (95% dužine staze).
            </p>
          </div>

          {data.hikes.length === 0 ? (
            <p className="muted">Niko još nije zabeležio prelazak ove staze.</p>
          ) : (
            <div className="hikes-table-wrap">
              <table className="hikes-table">
                <thead>
                  <tr>
                    <th>Datum</th>
                    <th>Planinar</th>
                    <th>Trajanje</th>
                    <th>Distanca</th>
                    <th>Vreme</th>
                    <th>Slika</th>
                  </tr>
                </thead>
                <tbody>
                  {data.hikes.map((hike) => (
                    <tr key={hike.id} className={hike.id === record?.id ? 'is-record' : undefined}>
                      <td>{formatDate(hike.hikedOn)}</td>
                      <td>{personName(hike)}</td>
                      <td>{formatHikeDuration(hike.durationMinutes)}</td>
                      <td>{hike.distanceKm} km</td>
                      <td>{WEATHER_LABELS[hike.weather]}</td>
                      <td>
                        {hike.imageId && (
                          <a href={imageUrl(hike.imageId)} target="_blank" rel="noreferrer">
                            <img className="hike-thumb" src={imageUrl(hike.imageId)} alt="Slika sa staze" />
                          </a>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </>
      )}
    </section>
  )
}
