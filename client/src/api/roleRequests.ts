/** Zahtev za ulogu autora (planinar) i odluka o zahtevima (admin). */
import { api } from './client'

export type RoleRequestStatus = 'PENDING' | 'APPROVED' | 'REJECTED'

export const STATUS_LABELS: Record<RoleRequestStatus, string> = {
  PENDING: 'Na čekanju',
  APPROVED: 'Odobren',
  REJECTED: 'Odbijen',
}

export interface RoleRequest {
  id: number
  status: RoleRequestStatus
  rejectionReason: string | null
  createdAt: string | null
  decidedAt: string | null
  user: { id: number; firstName: string; lastName: string; email: string }
}

/** Događaj koji admin dobija preko WebSocket-a kad stigne nov zahtev. */
export const NEW_REQUEST_EVENT = 'role_request:new'

export async function sendRoleRequest(): Promise<RoleRequest> {
  const response = await api.post<{ request: RoleRequest }>('/role-requests')
  return response.data.request
}

export async function getMyRoleRequest(): Promise<RoleRequest | null> {
  const response = await api.get<{ request: RoleRequest | null }>('/role-requests/me')
  return response.data.request
}

export async function listRoleRequests(status: RoleRequestStatus | 'ALL' = 'PENDING'): Promise<RoleRequest[]> {
  const response = await api.get<{ requests: RoleRequest[] }>('/admin/role-requests', { params: { status } })
  return response.data.requests
}

export async function approveRoleRequest(id: number): Promise<RoleRequest> {
  const response = await api.post<{ request: RoleRequest }>(`/admin/role-requests/${id}/approve`)
  return response.data.request
}

export async function rejectRoleRequest(id: number, reason: string): Promise<RoleRequest> {
  const response = await api.post<{ request: RoleRequest }>(`/admin/role-requests/${id}/reject`, { reason })
  return response.data.request
}
