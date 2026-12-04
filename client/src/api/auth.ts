/** Pozivi za registraciju, prijavu i odjavu. */
import axios from 'axios'
import type { ApiErrorBody, Session } from '../types'
import { api, errorMessage } from './client'

export type Gender = 'MALE' | 'FEMALE' | 'OTHER'

export const GENDER_LABELS: Record<Gender, string> = {
  MALE: 'Muški',
  FEMALE: 'Ženski',
  OTHER: 'Drugo',
}

export interface RegisterData {
  firstName: string
  lastName: string
  email: string
  password: string
  birthDate: string // GGGG-MM-DD
  gender: Gender
  country: string
  street: string
  streetNumber: string
}

export async function register(data: RegisterData): Promise<Session> {
  const response = await api.post<Session>('/auth/register', data)
  return response.data
}

export async function login(email: string, password: string): Promise<Session> {
  const response = await api.post<Session>('/auth/login', { email, password })
  return response.data
}

export async function logout(): Promise<void> {
  try {
    await api.post('/auth/logout')
  } catch {
    // token možda već ne važi; korisnik se svejedno odjavljuje na klijentu
  }
}

export interface ApiErrorInfo {
  code: string
  message: string
  details?: unknown
}

/** Greška iz odgovora Engine-a u jedinstvenom obliku {code, message, details}. */
export function readApiError(error: unknown): ApiErrorInfo {
  if (axios.isAxiosError<ApiErrorBody>(error) && error.response?.data?.error) {
    return error.response.data.error
  }
  return { code: 'network_error', message: errorMessage(error) }
}

/** Greške validacije sa servera (422): {polje: [poruke]} -> {polje: prva poruka}. */
export function fieldErrors(details: unknown): Record<string, string> {
  const result: Record<string, string> = {}
  if (details && typeof details === 'object') {
    for (const [field, messages] of Object.entries(details)) {
      result[field] = Array.isArray(messages) ? String(messages[0]) : String(messages)
    }
  }
  return result
}
