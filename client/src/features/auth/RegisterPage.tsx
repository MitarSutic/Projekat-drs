import { useState } from 'react'
import { Link, Navigate } from 'react-router'
import { fieldErrors, readApiError, register } from '../../api/auth'
import { useAuth } from '../../auth/context'
import { Field } from './Field'
import {
  EMPTY_USER_FORM,
  UserDataFields,
  cleanUserData,
  validateUserData,
  type FormErrors,
  type UserFormData,
} from './UserDataFields'
import './auth.css'

export default function RegisterPage() {
  const { user, signIn } = useAuth()
  const [form, setForm] = useState<UserFormData>(EMPTY_USER_FORM)
  const [password, setPassword] = useState('')
  const [confirmPassword, setConfirmPassword] = useState('')
  const [errors, setErrors] = useState<FormErrors>({})
  const [message, setMessage] = useState<string | null>(null)
  const [sending, setSending] = useState(false)

  if (user) {
    return <Navigate to="/" replace />
  }

  function validate(): FormErrors {
    const found = validateUserData(form)
    if (password.length < 8 || password.length > 128) {
      found.password = 'Lozinka mora imati od 8 do 128 znakova.'
    }
    if (confirmPassword !== password) found.confirmPassword = 'Lozinke se ne poklapaju.'
    return found
  }

  async function submit() {
    const found = validate()
    setErrors(found)
    setMessage(null)
    if (Object.keys(found).length > 0) return

    setSending(true)
    try {
      signIn(await register({ ...cleanUserData(form), password })) // odmah prijavljen
    } catch (error) {
      const apiError = readApiError(error)
      if (apiError.code === 'validation_error') {
        setErrors(fieldErrors(apiError.details))
      } else if (apiError.code === 'email_taken') {
        setErrors({ email: apiError.message })
      } else {
        setMessage(apiError.message)
      }
    } finally {
      setSending(false)
    }
  }

  return (
    <section className="auth-card wide">
      <h1>Registracija</h1>
      <form
        noValidate
        onSubmit={(event) => {
          event.preventDefault()
          void submit()
        }}
      >
        <div className="form-grid">
          <UserDataFields
            form={form}
            errors={errors}
            onChange={(name, value) => setForm((current) => ({ ...current, [name]: value }))}
          />
          <Field label="Lozinka (najmanje 8 znakova)" error={errors.password}>
            <input
              type="password"
              autoComplete="new-password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
            />
          </Field>
          <Field label="Ponovite lozinku" error={errors.confirmPassword}>
            <input
              type="password"
              autoComplete="new-password"
              value={confirmPassword}
              onChange={(e) => setConfirmPassword(e.target.value)}
            />
          </Field>
        </div>

        {message && <p className="form-message bad">{message}</p>}

        <button type="submit" disabled={sending}>
          {sending ? 'Slanje…' : 'Napravi nalog'}
        </button>
      </form>
      <p className="muted">
        Već imate nalog? <Link to="/prijava">Prijavite se</Link>
      </p>
    </section>
  )
}
