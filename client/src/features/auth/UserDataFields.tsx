/** Polja ličnih podataka, zajednička za registraciju i izmenu profila. */
import { GENDER_LABELS, type Gender } from '../../api/auth'
import { EMAIL_PATTERN, Field } from './Field'

export interface UserFormData {
  firstName: string
  lastName: string
  email: string
  birthDate: string
  gender: string
  country: string
  street: string
  streetNumber: string
}

export type FormErrors = Record<string, string | undefined>

export const EMPTY_USER_FORM: UserFormData = {
  firstName: '', lastName: '', email: '', birthDate: '',
  gender: '', country: '', street: '', streetNumber: '',
}

// ista ograničenja kao na serveru (engine/app/schemas/auth.py)
const TEXT_LIMITS: [keyof UserFormData, number][] = [
  ['firstName', 50], ['lastName', 50], ['country', 80], ['street', 120], ['streetNumber', 20],
]

export function validateUserData(form: UserFormData): FormErrors {
  const errors: FormErrors = {}

  for (const [name, max] of TEXT_LIMITS) {
    const value = form[name].trim()
    if (!value) errors[name] = 'Obavezno polje.'
    else if (value.length > max) errors[name] = `Najviše ${max} znakova.`
  }

  const email = form.email.trim()
  if (!email) errors.email = 'Obavezno polje.'
  else if (!EMAIL_PATTERN.test(email) || email.length > 255) errors.email = 'Email nije ispravan.'

  if (!form.birthDate) errors.birthDate = 'Obavezno polje.'
  else {
    const year = Number(form.birthDate.slice(0, 4))
    const today = new Date().toISOString().slice(0, 10)
    if (form.birthDate >= today || year < 1900) errors.birthDate = 'Datum rođenja nije ispravan.'
  }

  if (!(form.gender in GENDER_LABELS)) errors.gender = 'Izaberite pol.'
  return errors
}

/** Podaci spremni za slanje: bez razmaka oko teksta. */
export function cleanUserData(form: UserFormData) {
  return {
    firstName: form.firstName.trim(),
    lastName: form.lastName.trim(),
    email: form.email.trim(),
    birthDate: form.birthDate,
    gender: form.gender as Gender,
    country: form.country.trim(),
    street: form.street.trim(),
    streetNumber: form.streetNumber.trim(),
  }
}

interface Props {
  form: UserFormData
  errors: FormErrors
  onChange: (name: keyof UserFormData, value: string) => void
}

export function UserDataFields({ form, errors, onChange }: Props) {
  const input = (name: keyof UserFormData, autoComplete?: string, type = 'text') => (
    <input
      type={type}
      autoComplete={autoComplete}
      value={form[name]}
      onChange={(event) => onChange(name, event.target.value)}
    />
  )

  return (
    <>
      <Field label="Ime" error={errors.firstName}>{input('firstName', 'given-name')}</Field>
      <Field label="Prezime" error={errors.lastName}>{input('lastName', 'family-name')}</Field>
      <Field label="Email" error={errors.email}>{input('email', 'email', 'email')}</Field>
      <Field label="Datum rođenja" error={errors.birthDate}>{input('birthDate', 'bday', 'date')}</Field>
      <Field label="Pol" error={errors.gender}>
        <select value={form.gender} onChange={(event) => onChange('gender', event.target.value)}>
          <option value="">Izaberite…</option>
          {Object.entries(GENDER_LABELS).map(([value, label]) => (
            <option key={value} value={value}>
              {label}
            </option>
          ))}
        </select>
      </Field>
      <Field label="Država" error={errors.country}>{input('country', 'country-name')}</Field>
      <Field label="Ulica" error={errors.street}>{input('street', 'address-line1')}</Field>
      <Field label="Broj" error={errors.streetNumber}>{input('streetNumber')}</Field>
    </>
  )
}
