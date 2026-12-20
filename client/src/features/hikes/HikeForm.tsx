import { useState, type ChangeEvent } from 'react'
import { fieldErrors, readApiError } from '../../api/auth'
import {
  MAX_DISTANCE_KM,
  MAX_DURATION_MINUTES,
  WEATHER_LABELS,
  uploadHikeImage,
  type Hike,
  type HikeInput,
  type WeatherCondition,
} from '../../api/hikes'
import { Field } from '../auth/Field'
import '../auth/auth.css'
import { IMAGE_ACCEPT, imageFileError } from './imageFile'
import './hikes.css'

interface FormData {
  hikedOn: string
  hours: string
  minutes: string
  distanceKm: string
  weather: WeatherCondition | ''
}

type FormErrors = Partial<Record<keyof HikeInput | 'image', string>>

/** Današnji datum po lokalnom vremenu (GGGG-MM-DD). */
function today(): string {
  const now = new Date()
  return new Date(now.getTime() - now.getTimezoneOffset() * 60_000).toISOString().slice(0, 10)
}

function toForm(hike?: Hike): FormData {
  if (!hike) return { hikedOn: today(), hours: '', minutes: '', distanceKm: '', weather: '' }
  return {
    hikedOn: hike.hikedOn,
    hours: String(Math.floor(hike.durationMinutes / 60)),
    minutes: String(hike.durationMinutes % 60),
    distanceKm: String(hike.distanceKm),
    weather: hike.weather,
  }
}

/** Ceo broj iz polja; prazno polje je 0, a neispravan unos NaN. */
function wholeNumber(value: string): number {
  if (value.trim() === '') return 0
  return /^\d+$/.test(value.trim()) ? Number(value) : Number.NaN
}

function validate(form: FormData, image: File | null): FormErrors {
  const errors: FormErrors = {}

  if (!form.hikedOn) errors.hikedOn = 'Obavezno polje.'
  else if (form.hikedOn > today() || form.hikedOn < '1950-01-01') {
    errors.hikedOn = 'Datum prelaska mora biti između 1950. godine i danas.'
  }

  const hours = wholeNumber(form.hours)
  const minutes = wholeNumber(form.minutes)
  const total = hours * 60 + minutes
  if (Number.isNaN(total) || minutes > 59) errors.durationMinutes = 'Unesite cele sate i minute (minuti 0–59).'
  else if (total < 1 || total > MAX_DURATION_MINUTES) errors.durationMinutes = 'Trajanje mora biti od 1 minuta do 7 dana.'

  const distance = Number(form.distanceKm.replace(',', '.'))
  if (form.distanceKm.trim() === '' || !Number.isFinite(distance) || distance <= 0 || distance > MAX_DISTANCE_KM) {
    errors.distanceKm = `Distanca mora biti veća od 0 i najviše ${MAX_DISTANCE_KM} km.`
  }

  if (!form.weather) errors.weather = 'Izaberite vremenske uslove.'

  if (image) {
    const imageError = imageFileError(image)
    if (imageError) errors.image = imageError
  }
  return errors
}

function toInput(form: FormData): HikeInput {
  return {
    hikedOn: form.hikedOn,
    durationMinutes: wholeNumber(form.hours) * 60 + wholeNumber(form.minutes),
    distanceKm: Number(form.distanceKm.replace(',', '.')),
    weather: form.weather as WeatherCondition,
  }
}

interface Props {
  /** Zapis koji se menja; bez njega forma pravi nov prelazak. */
  initial?: Hike
  submitLabel: string
  /** Čuva podatke (dodavanje ili izmena) i vraća sačuvan zapis. */
  save: (data: HikeInput) => Promise<Hike>
  /** Poziva se posle čuvanja; warning je poruka ako slika nije otpremljena. */
  onSaved: (hike: Hike, warning: string | null) => void
  onCancel: () => void
}

/** Forma za prelazak: datum, trajanje, distanca, vremenski uslovi i opciona slika. */
export default function HikeForm({ initial, submitLabel, save, onSaved, onCancel }: Props) {
  const [form, setForm] = useState<FormData>(() => toForm(initial))
  const [image, setImage] = useState<File | null>(null)
  const [errors, setErrors] = useState<FormErrors>({})
  const [message, setMessage] = useState<string | null>(null)
  const [saving, setSaving] = useState(false)

  const set = (name: keyof FormData) => (event: ChangeEvent<HTMLInputElement | HTMLSelectElement>) => {
    const value = event.target.value
    setForm((current) => ({ ...current, [name]: value }))
  }

  async function submit() {
    const found = validate(form, image)
    setErrors(found)
    setMessage(null)
    if (Object.keys(found).length > 0) return

    setSaving(true)
    let saved: Hike
    try {
      saved = await save(toInput(form))
    } catch (error) {
      const apiError = readApiError(error)
      if (apiError.code === 'validation_error') setErrors(fieldErrors(apiError.details))
      else setMessage(apiError.message)
      setSaving(false)
      return
    }

    let warning: string | null = null
    if (image) {
      try {
        saved = await uploadHikeImage(saved.id, image)
      } catch (error) {
        warning = `Prelazak je sačuvan, ali slika nije: ${readApiError(error).message}`
      }
    }
    setSaving(false)
    onSaved(saved, warning)
  }

  return (
    <form
      className="hike-form"
      noValidate
      onSubmit={(event) => {
        event.preventDefault()
        void submit()
      }}
    >
      <div className="form-grid">
        <Field label="Datum prelaska" error={errors.hikedOn}>
          <input type="date" max={today()} value={form.hikedOn} onChange={set('hikedOn')} />
        </Field>
        <Field label="Vremenski uslovi" error={errors.weather}>
          <select value={form.weather} onChange={set('weather')}>
            <option value="">Izaberite…</option>
            {(Object.keys(WEATHER_LABELS) as WeatherCondition[]).map((value) => (
              <option key={value} value={value}>
                {WEATHER_LABELS[value]}
              </option>
            ))}
          </select>
        </Field>
        <Field label="Trajanje: sati" error={errors.durationMinutes}>
          <input type="number" min={0} step={1} inputMode="numeric" value={form.hours} onChange={set('hours')} />
        </Field>
        <Field label="Trajanje: minuti">
          <input type="number" min={0} max={59} step={1} inputMode="numeric" value={form.minutes} onChange={set('minutes')} />
        </Field>
        <Field label="Pređena distanca (km)" error={errors.distanceKm}>
          <input type="number" min={0} step={0.1} inputMode="decimal" value={form.distanceKm} onChange={set('distanceKm')} />
        </Field>
        <Field label={initial?.imageId ? 'Nova slika (opciono)' : 'Slika sa staze (opciono)'} error={errors.image}>
          <input
            type="file"
            accept={IMAGE_ACCEPT}
            onChange={(event) => setImage(event.target.files?.[0] ?? null)}
          />
        </Field>
      </div>
      {message && <p className="bad form-message">{message}</p>}
      <div className="hike-actions">
        <button type="submit" className="primary" disabled={saving}>
          {saving ? 'Čuvanje…' : submitLabel}
        </button>
        <button type="button" disabled={saving} onClick={onCancel}>
          Odustani
        </button>
      </div>
    </form>
  )
}
