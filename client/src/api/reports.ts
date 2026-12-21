/** PDF izveštaj (samo administrator). Izveštaj pravi worker, pa zahtev ne čeka da bude gotov. */
import axios from 'axios'
import { api } from './client'

/** Vrednosti moraju da se poklapaju sa ReportStatus u engine/app/models/enums.py. */
export type ReportStatus = 'PENDING' | 'READY' | 'FAILED'

export interface Report {
  id: number
  status: ReportStatus
  createdAt: string | null
}

/** Adminu koji je tražio izveštaj, kad je gotov ili kad nije uspeo; podaci su Report. */
export const REPORT_READY_EVENT = 'report:ready'

export async function requestReport(): Promise<Report> {
  const response = await api.post<{ report: Report }>('/admin/reports')
  return response.data.report
}

export async function getReport(id: number): Promise<Report> {
  const response = await api.get<{ report: Report }>(`/admin/reports/${id}`)
  return response.data.report
}

/** Preuzima PDF. Običan link ne može, jer ruta traži token u zaglavlju. */
export async function downloadReport(id: number): Promise<void> {
  let file: Blob
  try {
    file = (await api.get<Blob>(`/admin/reports/${id}/file`, { responseType: 'blob' })).data
  } catch (error) {
    // i poruka greške stiže kao Blob, pa se ovde vraća u običan oblik
    if (axios.isAxiosError(error) && error.response?.data instanceof Blob) {
      error.response.data = JSON.parse(await error.response.data.text())
    }
    throw error
  }
  const url = URL.createObjectURL(file)
  const link = document.createElement('a')
  link.href = url
  link.download = `izvestaj-${id}.pdf`
  link.click()
  URL.revokeObjectURL(url)
}
