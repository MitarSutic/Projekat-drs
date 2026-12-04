import { useEffect, useRef } from 'react'
import { socket } from './socket'

/**
 * Sluša jedan Socket.IO događaj dok je komponenta prikazana.
 * Vezu otvara SocketProvider; ovde se samo dodaje i uklanja slušalac.
 *
 * Primer: useSocketEvent<StormAlert>('storm:alert', (alert) => setAlerts((a) => [alert, ...a]))
 */
export function useSocketEvent<T>(event: string, handler: (data: T) => void): void {
  // uvek poslednja verzija funkcije, bez ponovnog prijavljivanja na događaj
  const handlerRef = useRef(handler)
  useEffect(() => {
    handlerRef.current = handler
  })

  useEffect(() => {
    const listener = (data: T) => handlerRef.current(data)
    socket.on(event, listener)
    return () => {
      socket.off(event, listener)
    }
  }, [event])
}
