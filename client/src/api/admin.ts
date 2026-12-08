/** Administracija korisnika i brojači. */
import { api } from './client'
import type { Profile } from './users'

export interface AdminStats {
  users: { total: number; hikers: number; authors: number; admins: number }
  pendingRoleRequests: number
  trails: number
  hikes: number
}

export async function listUsers(): Promise<Profile[]> {
  const response = await api.get<{ users: Profile[] }>('/admin/users')
  return response.data.users
}

export async function deleteUser(id: number): Promise<void> {
  await api.delete(`/admin/users/${id}`)
}

export async function getStats(): Promise<AdminStats> {
  const response = await api.get<AdminStats>('/admin/stats')
  return response.data
}
