/** Staze, prognoza za vrh, top liste i profil autora. Polja se poklapaju sa engine/app/services/trails.py. */
import { api } from './client'

export type TrailType = 'LOOP' | 'ONE_WAY' | 'SUMMIT' | 'RIDGE' | 'RIVER' | 'OTHER'
export type Difficulty = 'EASY' | 'MODERATE' | 'DEMANDING'
export type Season = 'SPRING' | 'SUMMER' | 'AUTUMN' | 'WINTER' | 'ALL_YEAR'
export type StartTime = 'EARLY_MORNING' | 'MORNING' | 'MIDDAY' | 'AFTERNOON' | 'EVENING'

export const TRAIL_TYPE_LABELS: Record<TrailType, string> = {
  LOOP: 'Kružna',
  ONE_WAY: 'Jednosmerna',
  SUMMIT: 'Uspon na vrh',
  RIDGE: 'Grebenska',
  RIVER: 'Staza uz reku',
  OTHER: 'Ostalo',
}

export const DIFFICULTY_LABELS: Record<Difficulty, string> = {
  EASY: 'Laka',
  MODERATE: 'Srednja',
  DEMANDING: 'Zahtevna',
}

export const SEASON_LABELS: Record<Season, string> = {
  SPRING: 'Proleće',
  SUMMER: 'Leto',
  AUTUMN: 'Jesen',
  WINTER: 'Zima',
  ALL_YEAR: 'Cele godine',
}

export const START_TIME_LABELS: Record<StartTime, string> = {
  EARLY_MORNING: 'Rano ujutru',
  MORNING: 'Ujutru',
  MIDDAY: 'Oko podne',
  AFTERNOON: 'Popodne',
  EVENING: 'Uveče',
}

export const FLAG_LABELS = {
  isMarked: 'Markirana staza',
  hasWater: 'Izvor vode na stazi',
  hasLodge: 'Planinarski dom na stazi',
  kidFriendly: 'Pogodno za decu',
  petsAllowed: 'Dozvoljeni kućni ljubimci',
} as const

export type TrailFlag = keyof typeof FLAG_LABELS

export interface AuthorSummary {
  id: number
  firstName: string
  lastName: string
  avatarImageId: number | null
}

export interface TrailSummary {
  id: number
  name: string
  massif: string
  trailType: TrailType
  difficulty: Difficulty
  lengthKm: number
  ascentM: number
  highestPointM: number
  durationMinutes: number
  imageId: number | null
  author: AuthorSummary | null
  ratingAvg: number | null
  ratingCount: number
  favoriteCount: number
  createdAt: string | null
}

/** Podaci koje autor unosi (isti za dodavanje i izmenu). */
export interface TrailInput extends Record<TrailFlag, boolean> {
  name: string
  massif: string
  trailType: TrailType
  lengthKm: number
  ascentM: number
  highestPointM: number
  summitLat: number
  summitLon: number
  season: Season
  startTime: StartTime
  durationMinutes: number
  difficulty: Difficulty
  groupSize: number
  equipment: string
  steps: string[]
}

export interface Trail extends TrailSummary, TrailInput {
  updatedAt: string | null
  /** Odnos prijavljenog korisnika prema stazi (ocena, omiljena, praćenje). */
  me: { rating: number | null; favorite: boolean; following: boolean }
}

export type TrailSort = 'newest' | 'rating' | 'length' | 'name'

export interface TrailQuery {
  q?: string
  massif?: string
  difficulty?: Difficulty | ''
  trailType?: TrailType | ''
  authorId?: number
  sort?: TrailSort
  page?: number
  perPage?: number
}

export interface TrailPage {
  trails: TrailSummary[]
  total: number
  page: number
  perPage: number
}

export async function listTrails(query: TrailQuery = {}): Promise<TrailPage> {
  // prazne vrednosti se ne šalju
  const params = Object.fromEntries(Object.entries(query).filter(([, value]) => value !== '' && value != null))
  const response = await api.get<TrailPage>('/trails', { params })
  return response.data
}

export async function popularTrails(): Promise<TrailSummary[]> {
  const response = await api.get<{ trails: TrailSummary[] }>('/trails/popular')
  return response.data.trails
}

export async function listMassifs(): Promise<string[]> {
  const response = await api.get<{ massifs: string[] }>('/trails/massifs')
  return response.data.massifs
}

export async function getTrail(id: number): Promise<Trail> {
  const response = await api.get<{ trail: Trail }>(`/trails/${id}`)
  return response.data.trail
}

export async function createTrail(data: TrailInput): Promise<Trail> {
  const response = await api.post<{ trail: Trail }>('/trails', data)
  return response.data.trail
}

export async function updateTrail(id: number, data: TrailInput): Promise<Trail> {
  const response = await api.put<{ trail: Trail }>(`/trails/${id}`, data)
  return response.data.trail
}

export async function deleteTrail(id: number): Promise<void> {
  await api.delete(`/trails/${id}`)
}

export async function uploadTrailImage(id: number, file: File): Promise<Trail> {
  const form = new FormData()
  form.append('image', file)
  const response = await api.put<{ trail: Trail }>(`/trails/${id}/image`, form)
  return response.data.trail
}

// ---------- prognoza (api/weather.py) ----------

export interface WeatherNow {
  temperature: number
  wind_speed: number
  precipitation: number
  visibility: number | null
  weather_code: number
}

export interface WeatherDay {
  date: string
  temp_min: number
  temp_max: number
  precipitation: number
  wind_max: number
  weather_code: number
}

export interface TrailWeather {
  trail_id: number
  summit: { lat: number; lon: number }
  forecast: { current: WeatherNow; daily: WeatherDay[] }
  fetched_at: string
  stale: boolean
  note: string | null
}

export async function getTrailWeather(id: number): Promise<TrailWeather> {
  const response = await api.get<TrailWeather>(`/trails/${id}/weather`)
  return response.data
}

// ---------- autori ----------

export interface TopAuthor extends AuthorSummary {
  ratingAvg: number
  ratingCount: number
  trailCount: number
}

export interface AuthorProfile extends AuthorSummary {
  country: string
  role: string
  joinedAt: string | null
  trailCount: number
  ratingAvg: number | null
  ratingCount: number
  highestSummit: { trailId: number; trailName: string; highestPointM: number; hikedOn: string } | null
  trails: TrailSummary[]
}

export async function topAuthors(): Promise<TopAuthor[]> {
  const response = await api.get<{ authors: TopAuthor[] }>('/authors/top')
  return response.data.authors
}

export async function getAuthor(id: number): Promise<AuthorProfile> {
  const response = await api.get<{ author: AuthorProfile }>(`/authors/${id}`)
  return response.data.author
}

// ---------- prikaz ----------

export function formatDuration(minutes: number): string {
  const hours = Math.floor(minutes / 60)
  const rest = minutes % 60
  if (hours === 0) return `${rest} min`
  return rest === 0 ? `${hours} h` : `${hours} h ${rest} min`
}

export function formatRating(avg: number | null, count: number): string {
  return avg === null ? 'bez ocena' : `${avg.toFixed(1)} ★ (${count})`
}
