/** Profil prijavljenog korisnika i slika profila. */
import type { User } from '../types'
import type { Gender } from './auth'
import { ENGINE_URL, api } from './client'

export interface Profile extends User {
  birthDate: string
  gender: Gender
  country: string
  street: string
  streetNumber: string
  avatarImageId: number | null
  createdAt: string | null
}

export interface ProfileUpdate {
  firstName: string
  lastName: string
  email: string
  birthDate: string
  gender: Gender
  country: string
  street: string
  streetNumber: string
  currentPassword?: string
  newPassword?: string
}

export async function getMe(): Promise<Profile> {
  const response = await api.get<{ user: Profile }>('/users/me')
  return response.data.user
}

export async function updateMe(data: ProfileUpdate): Promise<Profile> {
  const response = await api.put<{ user: Profile }>('/users/me', data)
  return response.data.user
}

export async function uploadAvatar(file: File): Promise<Profile> {
  const form = new FormData()
  form.append('avatar', file)
  const response = await api.put<{ user: Profile }>('/users/me/avatar', form)
  return response.data.user
}

/** Adresa slike za <img src>; slike su javne, ne traže token. */
export function imageUrl(imageId: number): string {
  return `${ENGINE_URL}/api/images/${imageId}`
}
