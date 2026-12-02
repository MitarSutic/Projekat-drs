/** Tipovi koje dele stranice. Vrednosti moraju da se poklapaju sa engine/app/models/enums.py. */
export type Role = 'HIKER' | 'AUTHOR' | 'ADMIN'

export const ROLE_LABELS: Record<Role, string> = {
  HIKER: 'Planinar',
  AUTHOR: 'Autor',
  ADMIN: 'Administrator',
}

export interface User {
  id: number
  firstName: string
  lastName: string
  email: string
  role: Role
}

export interface Session {
  token: string
  user: User
}

export interface ApiErrorBody {
  error: { code: string; message: string; details?: unknown }
}

export type ServiceState = 'ok' | 'unavailable'

export interface Health {
  status: 'ok' | 'error'
  services: { database: ServiceState; redis: ServiceState }
}
