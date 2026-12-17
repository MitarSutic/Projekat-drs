/** Dnevnik prelazaka: zapisi korisnika, prelasci staze i rekord. */
import { api } from './client'

/** Vrednosti moraju da se poklapaju sa WeatherCondition u engine/app/models/enums.py. */
export type WeatherCondition = 'SUNNY' | 'CLOUDY' | 'RAIN' | 'SNOW' | 'FOG'

export const WEATHER_LABELS: Record<WeatherCondition, string> = {
  SUNNY: 'Sunčano',
  CLOUDY: 'Oblačno',
  RAIN: 'Kiša',
  SNOW: 'Sneg',
  FOG: 'Magla',
}

/** Javni podaci o korisniku uz zapis ili komentar. */
export interface Person {
  id: number
  firstName: string
  lastName: string
  avatarImageId: number | null
}

export interface Hike {
  id: number
  trailId: number
  hikedOn: string // GGGG-MM-DD
  durationMinutes: number
  distanceKm: number
  weather: WeatherCondition
  imageId: number | null
  createdAt: string | null
  user: Person | null
  trail: { id: number; name: string; massif: string } | null
}

/** Podaci koje korisnik unosi (isti za dodavanje i izmenu). */
export interface HikeInput {
  hikedOn: string
  durationMinutes: number
  distanceKm: number
  weather: WeatherCondition
}

export interface TrailHikeList {
  hikes: Hike[]
  /** Najbrži prelazak sa bar recordMinDistanceKm pređenih kilometara (ili null). */
  record: Hike | null
  recordMinDistanceKm: number
}

/** Granice moraju da se poklapaju sa engine/app/schemas/hike.py. */
export const MAX_DURATION_MINUTES = 7 * 24 * 60
export const MAX_DISTANCE_KM = 1000

export async function listTrailHikes(trailId: number): Promise<TrailHikeList> {
  const response = await api.get<TrailHikeList>(`/trails/${trailId}/hikes`)
  return response.data
}

export async function createHike(trailId: number, data: HikeInput): Promise<Hike> {
  const response = await api.post<{ hike: Hike }>(`/trails/${trailId}/hikes`, data)
  return response.data.hike
}

export async function listMyHikes(): Promise<Hike[]> {
  const response = await api.get<{ hikes: Hike[] }>('/me/hikes')
  return response.data.hikes
}

export async function updateHike(id: number, data: HikeInput): Promise<Hike> {
  const response = await api.put<{ hike: Hike }>(`/hikes/${id}`, data)
  return response.data.hike
}

export async function deleteHike(id: number): Promise<void> {
  await api.delete(`/hikes/${id}`)
}

export async function uploadHikeImage(id: number, file: File): Promise<Hike> {
  const form = new FormData()
  form.append('image', file)
  const response = await api.put<{ hike: Hike }>(`/hikes/${id}/image`, form)
  return response.data.hike
}

/** 275 -> "4 h 35 min" */
export function formatHikeDuration(minutes: number): string {
  const hours = Math.floor(minutes / 60)
  const rest = minutes % 60
  if (hours === 0) return `${rest} min`
  return rest === 0 ? `${hours} h` : `${hours} h ${rest} min`
}

/** "2026-10-04" -> "4. 10. 2026." (bez pomeranja zbog vremenske zone) */
export function formatDate(isoDate: string): string {
  const [year, month, day] = isoDate.slice(0, 10).split('-').map(Number)
  return `${day}. ${month}. ${year}.`
}
