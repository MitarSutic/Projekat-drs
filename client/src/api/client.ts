/** Jedino mesto sa kog klijent razgovara sa Engine-om. */
import axios from 'axios'
import { clearSession, loadSession } from '../auth/storage'
import type { ApiErrorBody } from '../types'

export const ENGINE_URL: string = import.meta.env.VITE_API_URL ?? 'http://127.0.0.1:5000'

export const api = axios.create({
  baseURL: `${ENGINE_URL}/api`,
  timeout: 10_000,
})

api.interceptors.request.use((config) => {
  const session = loadSession()
  if (session) {
    config.headers.Authorization = `Bearer ${session.token}`
  }
  return config
})

api.interceptors.response.use(undefined, (error) => {
  // istekao ili poništen token: odjavi korisnika
  if (axios.isAxiosError(error) && error.response?.status === 401 && loadSession()) {
    clearSession()
  }
  return Promise.reject(error)
})

/** Poruka za korisnika iz jedinstvenog formata greške Engine-a. */
export function errorMessage(error: unknown): string {
  if (axios.isAxiosError<ApiErrorBody>(error)) {
    return error.response?.data?.error?.message ?? 'Engine nije dostupan.'
  }
  return 'Došlo je do neočekivane greške.'
}
