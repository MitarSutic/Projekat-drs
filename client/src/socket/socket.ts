/** Jedna WebSocket (Socket.IO) veza za celu aplikaciju. */
import { io } from 'socket.io-client'
import { ENGINE_URL } from '../api/client'
import { loadSession } from '../auth/storage'

export const socket = io(ENGINE_URL, {
  autoConnect: false,
  // token se čita pri svakom povezivanju
  auth: (send) => send({ token: loadSession()?.token }),
})
