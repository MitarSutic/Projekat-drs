/** Praćenje staze i komentari. */
import { api } from './client'
import type { Person } from './hikes'

export interface Comment {
  id: number
  trailId: number
  title: string
  text: string
  imageId: number | null
  createdAt: string | null
  user: Person | null
}

export interface CommentInput {
  title: string
  text: string
}

/** Granice moraju da se poklapaju sa engine/app/schemas/comment.py. */
export const MAX_COMMENT_TITLE = 150
export const MAX_COMMENT_TEXT = 2000

export async function followTrail(trailId: number): Promise<boolean> {
  const response = await api.post<{ following: boolean }>(`/trails/${trailId}/follow`)
  return response.data.following
}

export async function unfollowTrail(trailId: number): Promise<boolean> {
  const response = await api.delete<{ following: boolean }>(`/trails/${trailId}/follow`)
  return response.data.following
}

export async function listComments(trailId: number): Promise<Comment[]> {
  const response = await api.get<{ comments: Comment[] }>(`/trails/${trailId}/comments`)
  return response.data.comments
}

export async function createComment(trailId: number, data: CommentInput): Promise<Comment> {
  const response = await api.post<{ comment: Comment }>(`/trails/${trailId}/comments`, data)
  return response.data.comment
}

export async function uploadCommentImage(id: number, file: File): Promise<Comment> {
  const form = new FormData()
  form.append('image', file)
  const response = await api.put<{ comment: Comment }>(`/comments/${id}/image`, form)
  return response.data.comment
}
