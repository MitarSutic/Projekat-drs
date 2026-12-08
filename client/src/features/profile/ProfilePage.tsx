import { useEffect, useState, type ChangeEvent } from 'react'
import { fieldErrors, readApiError } from '../../api/auth'
import { getMe, imageUrl, updateMe, uploadAvatar, type Profile } from '../../api/users'
import { useAuth } from '../../auth/context'
import { ROLE_LABELS } from '../../types'
import { Field } from '../auth/Field'
import {
  EMPTY_USER_FORM,
  UserDataFields,
  cleanUserData,
  validateUserData,
  type FormErrors,
  type UserFormData,
} from '../auth/UserDataFields'
import '../auth/auth.css'
import AuthorRequest from './AuthorRequest'
import './profile.css'

const MAX_AVATAR_BYTES = 5 * 1024 * 1024

function toForm(profile: Profile): UserFormData {
  return {
    firstName: profile.firstName,
    lastName: profile.lastName,
    email: profile.email,
    birthDate: profile.birthDate,
    gender: profile.gender,
    country: profile.country,
    street: profile.street,
    streetNumber: profile.streetNumber,
  }
}

const EMPTY_PASSWORDS = { currentPassword: '', newPassword: '', confirmPassword: '' }

export default function ProfilePage() {
  const { updateUser } = useAuth()
  const [profile, setProfile] = useState<Profile | null>(null)
  const [loadError, setLoadError] = useState<string | null>(null)

  const [form, setForm] = useState<UserFormData>(EMPTY_USER_FORM)
  const [passwords, setPasswords] = useState(EMPTY_PASSWORDS)
  const [errors, setErrors] = useState<FormErrors>({})
  const [message, setMessage] = useState<{ ok: boolean; text: string } | null>(null)
  const [saving, setSaving] = useState(false)

  const [avatarMessage, setAvatarMessage] = useState<string | null>(null)
  const [uploading, setUploading] = useState(false)

  useEffect(() => {
    let active = true
    getMe()
      .then((loaded) => {
        if (!active) return
        setProfile(loaded)
        setForm(toForm(loaded))
        updateUser(loaded) // npr. uloga se promenila kada je admin odobrio zahtev
      })
      .catch((error: unknown) => {
        if (active) setLoadError(readApiError(error).message)
      })
    return () => {
      active = false
    }
  }, [updateUser])

  function applyProfile(updated: Profile) {
    setProfile(updated)
    setForm(toForm(updated))
    updateUser(updated) // da i ostatak aplikacije vidi nove podatke
  }

  function validate(): FormErrors {
    const found = validateUserData(form)
    const { currentPassword, newPassword, confirmPassword } = passwords
    if (newPassword || currentPassword || confirmPassword) {
      if (!currentPassword) found.currentPassword = 'Unesite trenutnu lozinku.'
      if (newPassword.length < 8 || newPassword.length > 128) {
        found.newPassword = 'Lozinka mora imati od 8 do 128 znakova.'
      }
      if (confirmPassword !== newPassword) found.confirmPassword = 'Lozinke se ne poklapaju.'
    }
    return found
  }

  async function save() {
    const found = validate()
    setErrors(found)
    setMessage(null)
    if (Object.keys(found).length > 0) return

    setSaving(true)
    try {
      const changePassword = passwords.newPassword !== ''
      applyProfile(
        await updateMe({
          ...cleanUserData(form),
          ...(changePassword
            ? { currentPassword: passwords.currentPassword, newPassword: passwords.newPassword }
            : {}),
        }),
      )
      setPasswords(EMPTY_PASSWORDS)
      setMessage({ ok: true, text: changePassword ? 'Podaci i lozinka su sačuvani.' : 'Podaci su sačuvani.' })
    } catch (error) {
      const apiError = readApiError(error)
      if (apiError.code === 'validation_error') setErrors(fieldErrors(apiError.details))
      else if (apiError.code === 'email_taken') setErrors({ email: apiError.message })
      else setMessage({ ok: false, text: apiError.message })
    } finally {
      setSaving(false)
    }
  }

  async function changeAvatar(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0]
    event.target.value = '' // da isti fajl može ponovo da se izabere
    if (!file) return

    if (!['image/png', 'image/jpeg'].includes(file.type)) {
      setAvatarMessage('Dozvoljene su samo JPG i PNG slike.')
      return
    }
    if (file.size > MAX_AVATAR_BYTES) {
      setAvatarMessage('Slika može imati najviše 5 MB.')
      return
    }

    setUploading(true)
    setAvatarMessage(null)
    try {
      applyProfile(await uploadAvatar(file))
    } catch (error) {
      setAvatarMessage(readApiError(error).message)
    } finally {
      setUploading(false)
    }
  }

  if (loadError) return <p className="bad">{loadError}</p>
  if (!profile) return <p className="muted">Učitavanje profila…</p>

  const initials = `${profile.firstName[0] ?? ''}${profile.lastName[0] ?? ''}`.toUpperCase()
  const setPassword = (name: keyof typeof EMPTY_PASSWORDS) => (event: ChangeEvent<HTMLInputElement>) => {
    const value = event.target.value
    setPasswords((current) => ({ ...current, [name]: value }))
  }

  return (
    <section className="profile">
      <div className="profile-header">
        {profile.avatarImageId ? (
          <img className="avatar" src={imageUrl(profile.avatarImageId)} alt="Slika profila" />
        ) : (
          <div className="avatar avatar-empty">{initials}</div>
        )}
        <div>
          <h1>
            {profile.firstName} {profile.lastName}
          </h1>
          <p className="muted">
            {ROLE_LABELS[profile.role]}
            {profile.createdAt && ` · član od ${new Date(profile.createdAt).toLocaleDateString('sr-RS')}`}
          </p>
          <label className="avatar-upload">
            {uploading ? 'Otpremanje…' : 'Promeni sliku (JPG/PNG, do 5 MB)'}
            <input type="file" accept="image/png,image/jpeg" disabled={uploading} onChange={changeAvatar} />
          </label>
          {avatarMessage && <p className="bad">{avatarMessage}</p>}
        </div>
      </div>

      <form
        className="auth-card wide"
        noValidate
        onSubmit={(event) => {
          event.preventDefault()
          void save()
        }}
      >
        <h2>Lični podaci</h2>
        <div className="form-grid">
          <UserDataFields
            form={form}
            errors={errors}
            onChange={(name, value) => setForm((current) => ({ ...current, [name]: value }))}
          />
        </div>

        <h2>Promena lozinke</h2>
        <p className="muted">Ostavite prazno ako ne menjate lozinku.</p>
        <div className="form-grid">
          <Field label="Trenutna lozinka" error={errors.currentPassword}>
            <input
              type="password"
              autoComplete="current-password"
              value={passwords.currentPassword}
              onChange={setPassword('currentPassword')}
            />
          </Field>
          <Field label="Nova lozinka" error={errors.newPassword}>
            <input
              type="password"
              autoComplete="new-password"
              value={passwords.newPassword}
              onChange={setPassword('newPassword')}
            />
          </Field>
          <Field label="Ponovite novu lozinku" error={errors.confirmPassword}>
            <input
              type="password"
              autoComplete="new-password"
              value={passwords.confirmPassword}
              onChange={setPassword('confirmPassword')}
            />
          </Field>
        </div>

        {message && <p className={message.ok ? 'form-message ok' : 'form-message bad'}>{message.text}</p>}

        <button type="submit" disabled={saving}>
          {saving ? 'Čuvanje…' : 'Sačuvaj izmene'}
        </button>
      </form>

      <AuthorRequest role={profile.role} />
    </section>
  )
}
