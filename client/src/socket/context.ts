import { createContext } from 'react'

export interface SocketState {
  /** Da li WebSocket veza sa Engine-om trenutno radi. */
  connected: boolean
}

export const SocketContext = createContext<SocketState>({ connected: false })
