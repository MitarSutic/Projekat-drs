import { Route, Routes } from 'react-router'
import Layout from './components/Layout'
import NotFoundPage from './components/NotFoundPage'
import AdminPage from './features/admin/AdminPage'
import LoginPage from './features/auth/LoginPage'
import RegisterPage from './features/auth/RegisterPage'
import AuthorPage from './features/authors/AuthorPage'
import FavoritesPage from './features/hikes/FavoritesPage'
import MyHikesPage from './features/hikes/MyHikesPage'
import HomePage from './features/home/HomePage'
import NotificationsPage from './features/notifications/NotificationsPage'
import ProfilePage from './features/profile/ProfilePage'
import TrailDetailsPage from './features/trails/TrailDetailsPage'
import TrailFormPage from './features/trails/TrailFormPage'
import TrailListPage from './features/trails/TrailListPage'

// Kada prijava proradi, rute zaštititi komponentom auth/ProtectedRoute.
export default function App() {
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route index element={<HomePage />} />
        <Route path="prijava" element={<LoginPage />} />
        <Route path="registracija" element={<RegisterPage />} />
        <Route path="staze" element={<TrailListPage />} />
        <Route path="staze/nova" element={<TrailFormPage />} />
        <Route path="staze/:trailId" element={<TrailDetailsPage />} />
        <Route path="staze/:trailId/izmena" element={<TrailFormPage />} />
        <Route path="dnevnik" element={<MyHikesPage />} />
        <Route path="omiljene" element={<FavoritesPage />} />
        <Route path="profil" element={<ProfilePage />} />
        <Route path="autori/:authorId" element={<AuthorPage />} />
        <Route path="obavestenja" element={<NotificationsPage />} />
        <Route path="admin" element={<AdminPage />} />
        <Route path="*" element={<NotFoundPage />} />
      </Route>
    </Routes>
  )
}
