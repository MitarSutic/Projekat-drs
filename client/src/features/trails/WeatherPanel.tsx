import { useEffect, useState } from 'react'
import { readApiError } from '../../api/auth'
import { getTrailWeather, type TrailWeather } from '../../api/trails'

// WMO kodovi vremena koje vraća Open-Meteo
function describe(code: number): string {
  if (code === 0) return '☀️ vedro'
  if (code <= 3) return '⛅ delimično oblačno'
  if (code <= 48) return '🌫️ magla'
  if (code <= 57) return '🌦️ rosulja'
  if (code <= 67) return '🌧️ kiša'
  if (code <= 77) return '🌨️ sneg'
  if (code <= 82) return '🌧️ pljuskovi'
  if (code <= 86) return '🌨️ snežni pljuskovi'
  return '⛈️ grmljavina'
}

function weekday(date: string): string {
  return new Date(`${date}T12:00:00`).toLocaleDateString('sr-Latn-RS', { weekday: 'long', day: 'numeric', month: 'numeric' })
}

/**
 * Uslovi na vrhu. Učitavaju se posebnim zahtevom, pa greška prognoze
 * (API ne radi, breaker otvoren) ne utiče na ostatak stranice staze.
 */
export default function WeatherPanel({ trailId }: { trailId: number }) {
  const [weather, setWeather] = useState<TrailWeather | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    let active = true
    setWeather(null)
    setError(null)
    getTrailWeather(trailId)
      .then((loaded) => active && setWeather(loaded))
      .catch((err: unknown) => active && setError(readApiError(err).message))
    return () => {
      active = false
    }
  }, [trailId])

  return (
    <section className="trail-section weather">
      <h2>Uslovi na vrhu</h2>
      {error && <p className="muted">{error}</p>}
      {!weather && !error && <p className="muted">Učitavanje prognoze…</p>}
      {weather && (
        <>
          {weather.stale && <p className="weather-stale">⚠ {weather.note ?? 'Podaci možda nisu aktuelni.'}</p>}
          <div className="weather-now">
            <strong>{Math.round(weather.forecast.current.temperature)} °C</strong>
            <span>{describe(weather.forecast.current.weather_code)}</span>
            <span>vetar {Math.round(weather.forecast.current.wind_speed)} km/h</span>
            <span>padavine {weather.forecast.current.precipitation} mm</span>
            {weather.forecast.current.visibility !== null && (
              <span>vidljivost {(weather.forecast.current.visibility / 1000).toFixed(1)} km</span>
            )}
          </div>
          <div className="weather-days">
            {weather.forecast.daily.map((day) => (
              <div key={day.date} className="weather-day">
                <strong>{weekday(day.date)}</strong>
                <span>{describe(day.weather_code)}</span>
                <span>
                  {Math.round(day.temp_min)}° / {Math.round(day.temp_max)}°
                </span>
                <span>vetar do {Math.round(day.wind_max)} km/h</span>
                <span>padavine {day.precipitation} mm</span>
              </div>
            ))}
          </div>
          <p className="muted small">
            Ažurirano {new Date(weather.fetched_at).toLocaleString('sr-Latn-RS')} · Open-Meteo
          </p>
        </>
      )}
    </section>
  )
}
