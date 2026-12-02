import { useState } from 'react'
import { Link, Navigate, useLocation } from 'react-router'
import { login, readApiError } from '../../api/auth'
import { useAuth } from '../../auth/context'
import { EMAIL_PATTERN, Field } from './Field'
import './auth.css'

interface Errors {
  email?: string
  password?: string
}

function validate(email: string, password: string): Errors {
  const errors: Errors = {}
  if (!email.trim()) errors.email = 'Unesite email.'
  else if (!EMAIL_PATTERN.test(email.trim())) errors.email = 'Email nije ispravan.'
  if (!password) errors.password = 'Unesite lozinku.'
  return errors
}

export default function LoginPage() {
  const { user, signIn } = useAuth()
  const location = useLocation()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [errors, setErrors] = useState<Errors>({})
  const [message, setMessage] = useState<string | null>(null)
  const [sending, setSending] = useState(false)

  // posle prijave vraćamo korisnika na stranicu sa koje je preusmeren
  const from = (location.state as { from?: string } | null)?.from ?? '/'
  if (user) {
    return <Navigate to={from} replace />
  }

  async function submit() {
    const found = validate(email, password)
    setErrors(found)
    setMessage(null)
    if (Object.keys(found).length > 0) return

    setSending(true)
    try {
      signIn(await login(email.trim(), password))
    } catch (error) {
      const apiError = readApiError(error)
      const attemptsLeft = (apiError.details as { attemptsLeft?: number } | undefined)?.attemptsLeft
      setMessage(
        apiError.code === 'invalid_credentials' && attemptsLeft !== undefined
          ? `${apiError.message} Preostalo pokušaja: ${attemptsLeft}.`
          : apiError.message,
      )
    } finally {
      setSending(false)
    }
  }

  return (
    <section className="auth-card">
      <h1>Prijava</h1>
      <form
        noValidate
        onSubmit={(event) => {
          event.preventDefault()
          void submit()
        }}
      >
        <Field label="Email" error={errors.email}>
          <input type="email" autoComplete="email" value={email} onChange={(e) => setEmail(e.target.value)} />
        </Field>
        <Field label="Lozinka" error={errors.password}>
          <input
            type="password"
            autoComplete="current-password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
          />
        </Field>

        {message && <p className="form-message bad">{message}</p>}

        <button type="submit" disabled={sending}>
          {sending ? 'Prijava…' : 'Prijavi se'}
        </button>
      </form>
      <p className="muted">
        Nemate nalog? <Link to="/registracija">Registrujte se</Link>
      </p>
    </section>
  )
}
