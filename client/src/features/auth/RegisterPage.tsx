import { useState, type ChangeEvent } from 'react'
import { Link, Navigate } from 'react-router'
import { GENDER_LABELS, fieldErrors, readApiError, register, type Gender } from '../../api/auth'
import { useAuth } from '../../auth/context'
import { EMAIL_PATTERN, Field } from './Field'
import './auth.css'

interface Form {
  firstName: string
  lastName: string
  email: string
  password: string
  confirmPassword: string
  birthDate: string
  gender: string
  country: string
  street: string
  streetNumber: string
}

type Errors = Partial<Record<keyof Form, string>>

const EMPTY: Form = {
  firstName: '', lastName: '', email: '', password: '', confirmPassword: '',
  birthDate: '', gender: '', country: '', street: '', streetNumber: '',
}

// ista ograničenja kao na serveru (engine/app/schemas/auth.py)
const TEXT_LIMITS: [keyof Form, number][] = [
  ['firstName', 50], ['lastName', 50], ['country', 80], ['street', 120], ['streetNumber', 20],
]

function validate(form: Form): Errors {
  const errors: Errors = {}

  for (const [name, max] of TEXT_LIMITS) {
    const value = form[name].trim()
    if (!value) errors[name] = 'Obavezno polje.'
    else if (value.length > max) errors[name] = `Najviše ${max} znakova.`
  }

  const email = form.email.trim()
  if (!email) errors.email = 'Obavezno polje.'
  else if (!EMAIL_PATTERN.test(email) || email.length > 255) errors.email = 'Email nije ispravan.'

  if (form.password.length < 8 || form.password.length > 128) {
    errors.password = 'Lozinka mora imati od 8 do 128 znakova.'
  }
  if (form.confirmPassword !== form.password) errors.confirmPassword = 'Lozinke se ne poklapaju.'

  if (!form.birthDate) errors.birthDate = 'Obavezno polje.'
  else {
    const year = Number(form.birthDate.slice(0, 4))
    const today = new Date().toISOString().slice(0, 10)
    if (form.birthDate >= today || year < 1900) errors.birthDate = 'Datum rođenja nije ispravan.'
  }

  if (!(form.gender in GENDER_LABELS)) errors.gender = 'Izaberite pol.'
  return errors
}

export default function RegisterPage() {
  const { user, signIn } = useAuth()
  const [form, setForm] = useState<Form>(EMPTY)
  const [errors, setErrors] = useState<Errors>({})
  const [message, setMessage] = useState<string | null>(null)
  const [sending, setSending] = useState(false)

  if (user) {
    return <Navigate to="/" replace />
  }

  const update = (name: keyof Form) => (event: ChangeEvent<HTMLInputElement | HTMLSelectElement>) => {
    const value = event.target.value
    setForm((current) => ({ ...current, [name]: value }))
  }

  async function submit() {
    const found = validate(form)
    setErrors(found)
    setMessage(null)
    if (Object.keys(found).length > 0) return

    setSending(true)
    try {
      const session = await register({
        firstName: form.firstName.trim(),
        lastName: form.lastName.trim(),
        email: form.email.trim(),
        password: form.password,
        birthDate: form.birthDate,
        gender: form.gender as Gender,
        country: form.country.trim(),
        street: form.street.trim(),
        streetNumber: form.streetNumber.trim(),
      })
      signIn(session) // posle registracije korisnik je odmah prijavljen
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
          <Field label="Ime" error={errors.firstName}>
            <input autoComplete="given-name" value={form.firstName} onChange={update('firstName')} />
          </Field>
          <Field label="Prezime" error={errors.lastName}>
            <input autoComplete="family-name" value={form.lastName} onChange={update('lastName')} />
          </Field>
          <Field label="Email" error={errors.email}>
            <input type="email" autoComplete="email" value={form.email} onChange={update('email')} />
          </Field>
          <Field label="Datum rođenja" error={errors.birthDate}>
            <input type="date" value={form.birthDate} onChange={update('birthDate')} />
          </Field>
          <Field label="Lozinka (najmanje 8 znakova)" error={errors.password}>
            <input type="password" autoComplete="new-password" value={form.password} onChange={update('password')} />
          </Field>
          <Field label="Ponovite lozinku" error={errors.confirmPassword}>
            <input
              type="password"
              autoComplete="new-password"
              value={form.confirmPassword}
              onChange={update('confirmPassword')}
            />
          </Field>
          <Field label="Pol" error={errors.gender}>
            <select value={form.gender} onChange={update('gender')}>
              <option value="">Izaberite…</option>
              {Object.entries(GENDER_LABELS).map(([value, label]) => (
                <option key={value} value={value}>
                  {label}
                </option>
              ))}
            </select>
          </Field>
          <Field label="Država" error={errors.country}>
            <input autoComplete="country-name" value={form.country} onChange={update('country')} />
          </Field>
          <Field label="Ulica" error={errors.street}>
            <input autoComplete="address-line1" value={form.street} onChange={update('street')} />
          </Field>
          <Field label="Broj" error={errors.streetNumber}>
            <input value={form.streetNumber} onChange={update('streetNumber')} />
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
