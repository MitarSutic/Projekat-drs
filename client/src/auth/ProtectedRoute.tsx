import { Navigate, Outlet } from 'react-router'
import type { Role } from '../types'
import { useAuth } from './context'

/**
 * Primer: <Route element={<ProtectedRoute roles={['ADMIN']} />}> ... </Route>
 * Ovo je samo pogodnost na klijentu; prava provera je uvek na Engine-u.
 */
export default function ProtectedRoute({ roles }: { roles?: Role[] }) {
  const { user } = useAuth()

  if (!user) {
    return <Navigate to="/prijava" replace />
  }
  if (roles && !roles.includes(user.role)) {
    return <Navigate to="/" replace />
  }
  return <Outlet />
}
