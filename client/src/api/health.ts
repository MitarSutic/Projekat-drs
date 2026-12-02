import axios from 'axios'
import type { Health } from '../types'
import { api } from './client'

export async function fetchHealth(): Promise<Health> {
  try {
    const response = await api.get<Health>('/health')
    return response.data
  } catch (error) {
    // 503 i dalje nosi spisak servisa koji ne rade
    if (axios.isAxiosError<Health>(error) && error.response?.status === 503) {
      return error.response.data
    }
    throw error
  }
}
