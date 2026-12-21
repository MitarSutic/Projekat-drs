import { NavLink, Outlet } from 'react-router'
import { useAuth } from '../auth/context'
import NotificationToasts from '../features/notifications/NotificationToasts'
import { useNotifications } from '../features/notifications/context'
import type { Role } from '../types'

// roles: link vide samo korisnici sa tim ulogama (bez roles vide ga svi)
const LINKS: { to: string; label: string; roles?: Role[] }[] = [
  { to: '/', label: 'Početna' },
  { to: '/staze', label: 'Staze' },
  { to: '/dnevnik', label: 'Moj dnevnik' },
  { to: '/omiljene', label: 'Omiljene' },
  { to: '/obavestenja', label: 'Obaveštenja' },
  { to: '/profil', label: 'Profil' },
  { to: '/admin', label: 'Admin', roles: ['ADMIN'] },
]

export default function Layout() {
  const { user, signOut } = useAuth()
  const { unreadCount } = useNotifications()

  return (
    <>
      <header className="header">
        <span className="brand">Planinarske staze</span>
        <nav>
          {LINKS.filter((link) => !link.roles || (user !== null && link.roles.includes(user.role))).map((link) => (
            <NavLink key={link.to} to={link.to} end={link.to === '/'}>
              {link.label}
              {link.to === '/obavestenja' && unreadCount > 0 && (
                <span className="unread-badge" title="Nepročitana obaveštenja">
                  {unreadCount}
                </span>
              )}
            </NavLink>
          ))}
          {user ? (
            <button type="button" onClick={signOut}>
              Odjava
            </button>
          ) : (
            <NavLink to="/prijava">Prijava</NavLink>
          )}
        </nav>
      </header>
      <main className="content">
        <Outlet />
      </main>
      <NotificationToasts />
    </>
  )
}
