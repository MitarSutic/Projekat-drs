import { useContext } from 'react'
import { SocketContext } from './context'

/** Da li WebSocket veza radi. Vezu otvara i zatvara SocketProvider, ne stranica. */
export function useSocketStatus(): boolean {
  return useContext(SocketContext).connected
}
