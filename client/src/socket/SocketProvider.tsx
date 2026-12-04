import { useEffect, useMemo, useState, type ReactNode } from 'react'
import { useAuth } from '../auth/context'
import { SocketContext } from './context'
import { socket } from './socket'

/**
 * Jedina komponenta koja otvara i zatvara WebSocket vezu.
 *
 * Veza živi dok je aplikacija otvorena. Kad se korisnik prijavi, veza se otvara ponovo
 * sa tokenom, pa ga server stavlja u sobu "user:<id>" i poruke mu stižu na bilo kojoj
 * stranici. Pri odjavi se ta veza prekida (nova je bez tokena, samo za stanje sistema).
 *
 * Stranice ne pozivaju connect/disconnect, nego samo slušaju svoje događaje:
 *     useSocketEvent('storm:alert', (data) => ...)
 */
export function SocketProvider({ children }: { children: ReactNode }) {
  const { user } = useAuth()
  const userId = user?.id ?? null
  const [connected, setConnected] = useState(socket.connected)

  useEffect(() => {
    const onConnect = () => setConnected(true)
    const onDisconnect = () => setConnected(false)
    socket.on('connect', onConnect)
    socket.on('disconnect', onDisconnect)
    return () => {
      socket.off('connect', onConnect)
      socket.off('disconnect', onDisconnect)
    }
  }, [])

  useEffect(() => {
    // token se čita pri svakom povezivanju (socket.ts), pa nova veza nosi trenutnog korisnika
    socket.connect()
    return () => {
      socket.disconnect()
    }
  }, [userId])

  const value = useMemo(() => ({ connected }), [connected])
  return <SocketContext.Provider value={value}>{children}</SocketContext.Provider>
}
