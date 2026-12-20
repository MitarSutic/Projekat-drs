import { useEffect, useState, type ChangeEvent } from 'react'
import { Link, useLocation, useNavigate, useParams } from 'react-router'
import { fieldErrors, readApiError } from '../../api/auth'
import {
  DIFFICULTY_LABELS,
  FLAG_LABELS,
  SEASON_LABELS,
  START_TIME_LABELS,
  TRAIL_TYPE_LABELS,
  createTrail,
  getTrail,
  listMassifs,
  updateTrail,
  uploadTrailImage,
  type Difficulty,
  type Season,
  type StartTime,
  type Trail,
  type TrailFlag,
  type TrailInput,
  type TrailType,
} from '../../api/trails'
import { imageUrl } from '../../api/users'
import { useAuth } from '../../auth/context'
import { Field } from '../auth/Field'
import '../auth/auth.css'
import './trails.css'

const MAX_IMAGE_BYTES = 5 * 1024 * 1024
const MAX_STEPS = 30

/** Polja forme su tekst (kako ih daje <input>); u brojeve se pretvaraju pri slanju. */
interface TrailForm extends Record<TrailFlag, boolean> {
  name: string
  massif: string
  trailType: TrailType | ''
  lengthKm: string
  ascentM: string
  highestPointM: string
  summitLat: string
  summitLon: string
  season: Season | ''
  startTime: StartTime | ''
  hours: string
  minutes: string
  difficulty: Difficulty | ''
  groupSize: string
  equipment: string
  steps: string[]
}

type Errors = Partial<Record<string, string>>

const EMPTY_FORM: TrailForm = {
  name: '',
  massif: '',
  trailType: '',
  lengthKm: '',
  ascentM: '',
  highestPointM: '',
  summitLat: '',
  summitLon: '',
  season: '',
  startTime: '',
  hours: '',
  minutes: '0',
  difficulty: '',
  groupSize: '',
  equipment: '',
  steps: [''],
  isMarked: false,
  hasWater: false,
  hasLodge: false,
  kidFriendly: false,
  petsAllowed: false,
}

function toForm(trail: Trail): TrailForm {
  return {
    name: trail.name,
    massif: trail.massif,
    trailType: trail.trailType,
    lengthKm: String(trail.lengthKm),
    ascentM: String(trail.ascentM),
    highestPointM: String(trail.highestPointM),
    summitLat: String(trail.summitLat),
    summitLon: String(trail.summitLon),
    season: trail.season,
    startTime: trail.startTime,
    hours: String(Math.floor(trail.durationMinutes / 60)),
    minutes: String(trail.durationMinutes % 60),
    difficulty: trail.difficulty,
    groupSize: String(trail.groupSize),
    equipment: trail.equipment,
    steps: trail.steps.length > 0 ? trail.steps : [''],
    isMarked: trail.isMarked,
    hasWater: trail.hasWater,
    hasLodge: trail.hasLodge,
    kidFriendly: trail.kidFriendly,
    petsAllowed: trail.petsAllowed,
  }
}

function toNumber(value: string): number {
  return value.trim() === '' ? NaN : Number(value.replace(',', '.'))
}

function durationOf(form: TrailForm): number {
  return toNumber(form.hours || '0') * 60 + toNumber(form.minutes || '0')
}

/** Ista pravila kao TrailSchema na serveru. */
function validate(form: TrailForm): Errors {
  const errors: Errors = {}
  const text = (name: 'name' | 'massif' | 'equipment', max: number) => {
    const length = form[name].trim().length
    if (length < 1 || length > max) errors[name] = `Unesite od 1 do ${max} znakova.`
  }
  const range = (name: keyof TrailForm, low: number, high: number, message: string, integer = false) => {
    const value = toNumber(String(form[name]))
    if (Number.isNaN(value) || value < low || value > high || (integer && !Number.isInteger(value))) {
      errors[name] = message
    }
  }
  text('name', 200)
  text('massif', 100)
  text('equipment', 2000)
  if (!form.trailType) errors.trailType = 'Izaberite tip staze.'
  if (!form.season) errors.season = 'Izaberite sezonu.'
  if (!form.startTime) errors.startTime = 'Izaberite doba dana.'
  if (!form.difficulty) errors.difficulty = 'Izaberite težinu.'
  range('lengthKm', 0.1, 500, 'Dužina mora biti između 0,1 i 500 km.')
  range('ascentM', 0, 10000, 'Uspon mora biti ceo broj između 0 i 10000 m.', true)
  range('highestPointM', 0, 9000, 'Najviša tačka mora biti ceo broj između 0 i 9000 m.', true)
  range('summitLat', -90, 90, 'Geografska širina mora biti između -90 i 90.')
  range('summitLon', -180, 180, 'Geografska dužina mora biti između -180 i 180.')
  range('groupSize', 1, 100, 'Veličina grupe mora biti ceo broj između 1 i 100.', true)
  const duration = durationOf(form)
  if (!Number.isInteger(duration) || duration < 1 || duration > 10000) {
    errors.durationMinutes = 'Unesite trajanje (sati i minuti, ukupno do 10000 minuta).'
  }
  const steps = form.steps.map((step) => step.trim())
  if (steps.length < 1 || steps.some((step) => step.length < 1 || step.length > 1000)) {
    errors.steps = 'Svaka deonica mora imati opis (do 1000 znakova).'
  }
  return errors
}

function toInput(form: TrailForm): TrailInput {
  return {
    name: form.name.trim(),
    massif: form.massif.trim(),
    trailType: form.trailType as TrailType,
    lengthKm: toNumber(form.lengthKm),
    ascentM: toNumber(form.ascentM),
    highestPointM: toNumber(form.highestPointM),
    summitLat: toNumber(form.summitLat),
    summitLon: toNumber(form.summitLon),
    season: form.season as Season,
    startTime: form.startTime as StartTime,
    durationMinutes: durationOf(form),
    difficulty: form.difficulty as Difficulty,
    groupSize: toNumber(form.groupSize),
    equipment: form.equipment.trim(),
    steps: form.steps.map((step) => step.trim()),
    isMarked: form.isMarked,
    hasWater: form.hasWater,
    hasLodge: form.hasLodge,
    kidFriendly: form.kidFriendly,
    petsAllowed: form.petsAllowed,
  }
}

function Options<T extends string>({ labels }: { labels: Record<T, string> }) {
  return (
    <>
      <option value="">Izaberite…</option>
      {(Object.keys(labels) as T[]).map((key) => (
        <option key={key} value={key}>
          {labels[key]}
        </option>
      ))}
    </>
  )
}

export default function TrailFormPage() {
  const { trailId } = useParams()
  const editId = trailId ? Number(trailId) : null
  const { user } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const initialMessage = (location.state as { message?: string } | null)?.message ?? null

  const [form, setForm] = useState<TrailForm>(EMPTY_FORM)
  const [existing, setExisting] = useState<Trail | null>(null)
  const [loadError, setLoadError] = useState<string | null>(null)
  const [errors, setErrors] = useState<Errors>({})
  const [message, setMessage] = useState<string | null>(initialMessage)
  const [saving, setSaving] = useState(false)
  const [image, setImage] = useState<File | null>(null)
  const [massifs, setMassifs] = useState<string[]>([])

  useEffect(() => {
    listMassifs().then(setMassifs).catch(() => setMassifs([]))
  }, [])

  useEffect(() => {
    if (editId === null) return
    let active = true
    getTrail(editId)
      .then((trail) => {
        if (!active) return
        setExisting(trail)
        setForm(toForm(trail))
      })
      .catch((err: unknown) => active && setLoadError(readApiError(err).message))
    return () => {
      active = false
    }
  }, [editId])

  if (editId === null && user?.role !== 'AUTHOR') {
    return <p className="bad">Staze mogu da dodaju samo autori. Zahtev za ulogu autora šaljete sa stranice profila.</p>
  }
  if (loadError) return <p className="bad">{loadError}</p>
  if (editId !== null && !existing) return <p className="muted">Učitavanje staze…</p>
  if (existing && existing.author?.id !== user?.id) return <p className="bad">Samo autor staze može da je menja.</p>

  const set = (name: keyof TrailForm) => (event: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => {
    const value = event.target.value
    setForm((current) => ({ ...current, [name]: value }))
  }
  const setStep = (index: number, value: string) =>
    setForm((current) => ({ ...current, steps: current.steps.map((step, i) => (i === index ? value : step)) }))
  const moveStep = (index: number, delta: number) =>
    setForm((current) => {
      const steps = [...current.steps]
      const [step] = steps.splice(index, 1)
      steps.splice(index + delta, 0, step)
      return { ...current, steps }
    })

  function chooseImage(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0] ?? null
    setErrors((current) => ({ ...current, image: undefined }))
    if (file && !['image/png', 'image/jpeg'].includes(file.type)) {
      setErrors((current) => ({ ...current, image: 'Dozvoljene su samo JPG i PNG slike.' }))
      event.target.value = ''
      return
    }
    if (file && file.size > MAX_IMAGE_BYTES) {
      setErrors((current) => ({ ...current, image: 'Slika može imati najviše 5 MB.' }))
      event.target.value = ''
      return
    }
    setImage(file)
  }

  async function save() {
    const found = validate(form)
    setErrors(found)
    setMessage(null)
    if (Object.keys(found).length > 0) {
      setMessage('Proverite označena polja.')
      return
    }

    setSaving(true)
    let saved: Trail | null = null
    try {
      saved = editId === null ? await createTrail(toInput(form)) : await updateTrail(editId, toInput(form))
      if (image) await uploadTrailImage(saved.id, image)
      navigate(`/staze/${saved.id}`)
    } catch (err) {
      const apiError = readApiError(err)
      if (saved) {
        // staza je sačuvana, samo slika nije prošla: prelazimo na izmenu da se slika pošalje ponovo
        const text = `Staza je sačuvana, ali slika nije: ${apiError.message}`
        if (editId === null) navigate(`/staze/${saved.id}/izmena`, { replace: true, state: { message: text } })
        else setMessage(text)
      } else if (apiError.code === 'validation_error') {
        setErrors(fieldErrors(apiError.details))
        setMessage('Proverite označena polja.')
      } else {
        setMessage(apiError.message)
      }
    } finally {
      setSaving(false)
    }
  }

  return (
    <section>
      <p>
        <Link to={existing ? `/staze/${existing.id}` : '/staze'}>← Nazad</Link>
      </p>
      <form
        className="auth-card wide trail-form"
        noValidate
        onSubmit={(event) => {
          event.preventDefault()
          void save()
        }}
      >
        <h1>{existing ? 'Izmena staze' : 'Nova staza'}</h1>

        <Field label="Naziv staze" error={errors.name}>
          <input
            value={form.name}
            onChange={set('name')}
            maxLength={200}
            placeholder="npr. Stara planina – uspon na Midžor sa Babinog zuba"
          />
        </Field>

        <div className="form-grid">
          <Field label="Planinski masiv" error={errors.massif}>
            <input value={form.massif} onChange={set('massif')} maxLength={100} list="massif-list" />
            <datalist id="massif-list">
              {massifs.map((massif) => (
                <option key={massif} value={massif} />
              ))}
            </datalist>
          </Field>
          <Field label="Tip staze" error={errors.trailType}>
            <select value={form.trailType} onChange={set('trailType')}>
              <Options labels={TRAIL_TYPE_LABELS} />
            </select>
          </Field>
          <Field label="Težina" error={errors.difficulty}>
            <select value={form.difficulty} onChange={set('difficulty')}>
              <Options labels={DIFFICULTY_LABELS} />
            </select>
          </Field>
          <Field label="Dužina (km)" error={errors.lengthKm}>
            <input type="number" min="0.1" step="0.1" value={form.lengthKm} onChange={set('lengthKm')} />
          </Field>
          <Field label="Ukupan uspon (m)" error={errors.ascentM}>
            <input type="number" min="0" step="1" value={form.ascentM} onChange={set('ascentM')} />
          </Field>
          <Field label="Najviša tačka (m)" error={errors.highestPointM}>
            <input type="number" min="0" step="1" value={form.highestPointM} onChange={set('highestPointM')} />
          </Field>
          <Field label="Geografska širina vrha" error={errors.summitLat}>
            <input type="number" step="0.0001" value={form.summitLat} onChange={set('summitLat')} placeholder="43.3922" />
          </Field>
          <Field label="Geografska dužina vrha" error={errors.summitLon}>
            <input type="number" step="0.0001" value={form.summitLon} onChange={set('summitLon')} placeholder="22.5819" />
          </Field>
          <Field label="Preporučena sezona" error={errors.season}>
            <select value={form.season} onChange={set('season')}>
              <Options labels={SEASON_LABELS} />
            </select>
          </Field>
          <Field label="Doba dana za polazak" error={errors.startTime}>
            <select value={form.startTime} onChange={set('startTime')}>
              <Options labels={START_TIME_LABELS} />
            </select>
          </Field>
          <Field label="Procenjeno trajanje (sati i minuti)" error={errors.durationMinutes}>
            <span className="duration-inputs">
              <input type="number" min="0" step="1" value={form.hours} onChange={set('hours')} aria-label="Sati" /> h
              <input type="number" min="0" max="59" step="1" value={form.minutes} onChange={set('minutes')} aria-label="Minuti" /> min
            </span>
          </Field>
          <Field label="Preporučena veličina grupe" error={errors.groupSize}>
            <input type="number" min="1" step="1" value={form.groupSize} onChange={set('groupSize')} />
          </Field>
        </div>

        <Field label="Potrebna oprema" error={errors.equipment}>
          <textarea rows={3} value={form.equipment} onChange={set('equipment')} maxLength={2000} />
        </Field>

        <fieldset className="trail-steps-input">
          <legend>Opis rute po deonicama</legend>
          {form.steps.map((step, index) => (
            <div key={index} className="step-row">
              <span>{index + 1}.</span>
              <textarea rows={2} value={step} maxLength={1000} onChange={(event) => setStep(index, event.target.value)} />
              <div className="step-buttons">
                <button type="button" disabled={index === 0} onClick={() => moveStep(index, -1)} aria-label="Pomeri gore">
                  ↑
                </button>
                <button
                  type="button"
                  disabled={index === form.steps.length - 1}
                  onClick={() => moveStep(index, 1)}
                  aria-label="Pomeri dole"
                >
                  ↓
                </button>
                <button
                  type="button"
                  disabled={form.steps.length === 1}
                  onClick={() => setForm((current) => ({ ...current, steps: current.steps.filter((_, i) => i !== index) }))}
                  aria-label="Ukloni deonicu"
                >
                  ✕
                </button>
              </div>
            </div>
          ))}
          {errors.steps && <small className="bad">{errors.steps}</small>}
          <button
            type="button"
            disabled={form.steps.length >= MAX_STEPS}
            onClick={() => setForm((current) => ({ ...current, steps: [...current.steps, ''] }))}
          >
            + Dodaj deonicu
          </button>
        </fieldset>

        <fieldset className="trail-flags-input">
          <legend>Dodatne oznake</legend>
          {(Object.keys(FLAG_LABELS) as TrailFlag[]).map((flag) => (
            <label key={flag}>
              <input
                type="checkbox"
                checked={form[flag]}
                onChange={(event) => setForm((current) => ({ ...current, [flag]: event.target.checked }))}
              />{' '}
              {FLAG_LABELS[flag]}
            </label>
          ))}
        </fieldset>

        <Field label="Slika staze (JPG/PNG, do 5 MB)" error={errors.image}>
          {existing?.imageId && !image && <img className="form-image-preview" src={imageUrl(existing.imageId)} alt="Trenutna slika" />}
          <input type="file" accept="image/png,image/jpeg" onChange={chooseImage} />
        </Field>

        {message && <p className="form-message bad">{message}</p>}

        <button type="submit" disabled={saving}>
          {saving ? 'Čuvanje…' : existing ? 'Sačuvaj izmene' : 'Objavi stazu'}
        </button>
      </form>
    </section>
  )
}
