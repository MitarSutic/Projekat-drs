import { useEffect, useState } from 'react'
import { fieldErrors, readApiError } from '../../api/auth'
import {
  MAX_COMMENT_TEXT,
  MAX_COMMENT_TITLE,
  createComment,
  listComments,
  uploadCommentImage,
  type Comment,
} from '../../api/interactions'
import { imageUrl } from '../../api/users'
import { Field } from '../auth/Field'
import '../auth/auth.css'
import { IMAGE_ACCEPT, imageFileError } from '../hikes/imageFile'
import './interactions.css'

type FormErrors = Partial<Record<'title' | 'text' | 'image', string>>

const EMPTY_FORM = { title: '', text: '' }

function validate(form: typeof EMPTY_FORM, image: File | null): FormErrors {
  const errors: FormErrors = {}
  const title = form.title.trim()
  const text = form.text.trim()
  if (!title) errors.title = 'Unesite naslov.'
  else if (title.length > MAX_COMMENT_TITLE) errors.title = `Naslov može imati najviše ${MAX_COMMENT_TITLE} znakova.`
  if (!text) errors.text = 'Unesite tekst komentara.'
  else if (text.length > MAX_COMMENT_TEXT) errors.text = `Tekst može imati najviše ${MAX_COMMENT_TEXT} znakova.`
  if (image) {
    const imageError = imageFileError(image)
    if (imageError) errors.image = imageError
  }
  return errors
}

function CommentItem({ comment }: { comment: Comment }) {
  const user = comment.user
  const initials = user ? `${user.firstName[0] ?? ''}${user.lastName[0] ?? ''}`.toUpperCase() : '?'
  return (
    <li className="comment">
      {user?.avatarImageId ? (
        <img className="comment-avatar" src={imageUrl(user.avatarImageId)} alt="" />
      ) : (
        <div className="comment-avatar comment-avatar-empty">{initials}</div>
      )}
      <div className="comment-body">
        <p className="muted">
          {user ? `${user.firstName} ${user.lastName}` : 'Obrisan korisnik'}
          {comment.createdAt && ` · ${new Date(comment.createdAt).toLocaleDateString('sr-RS')}`}
        </p>
        <h3>{comment.title}</h3>
        <p className="comment-text">{comment.text}</p>
        {comment.imageId && (
          <a href={imageUrl(comment.imageId)} target="_blank" rel="noreferrer">
            <img className="comment-image" src={imageUrl(comment.imageId)} alt="Slika sa staze" />
          </a>
        )}
      </div>
    </li>
  )
}

/** Deo stranice staze: komentari i forma za nov komentar (naslov, tekst, opciona slika). */
export default function TrailComments({ trailId }: { trailId: number }) {
  const [comments, setComments] = useState<Comment[] | null>(null)
  const [loadError, setLoadError] = useState<string | null>(null)

  const [form, setForm] = useState(EMPTY_FORM)
  const [image, setImage] = useState<File | null>(null)
  const [fileKey, setFileKey] = useState(0) // nov ključ prazni polje za fajl posle slanja
  const [errors, setErrors] = useState<FormErrors>({})
  const [message, setMessage] = useState<{ ok: boolean; text: string } | null>(null)
  const [sending, setSending] = useState(false)

  useEffect(() => {
    let active = true
    setComments(null)
    listComments(trailId)
      .then((loaded) => active && setComments(loaded))
      .catch((reason: unknown) => active && setLoadError(readApiError(reason).message))
    return () => {
      active = false
    }
  }, [trailId])

  async function send() {
    const found = validate(form, image)
    setErrors(found)
    setMessage(null)
    if (Object.keys(found).length > 0) return

    setSending(true)
    let comment: Comment
    try {
      comment = await createComment(trailId, { title: form.title.trim(), text: form.text.trim() })
    } catch (reason) {
      const apiError = readApiError(reason)
      if (apiError.code === 'validation_error') setErrors(fieldErrors(apiError.details))
      else setMessage({ ok: false, text: apiError.message })
      setSending(false)
      return
    }

    let warning: string | null = null
    if (image) {
      try {
        comment = await uploadCommentImage(comment.id, image)
      } catch (reason) {
        warning = `Komentar je objavljen, ali slika nije: ${readApiError(reason).message}`
      }
    }
    setComments((current) => [comment, ...(current ?? [])])
    setForm(EMPTY_FORM)
    setImage(null)
    setFileKey((key) => key + 1)
    setMessage(warning ? { ok: false, text: warning } : { ok: true, text: 'Komentar je objavljen.' })
    setSending(false)
  }

  return (
    <section className="trail-section trail-comments">
      <h2>Komentari</h2>

      <form
        className="comment-form"
        noValidate
        onSubmit={(event) => {
          event.preventDefault()
          void send()
        }}
      >
        <Field label="Naslov" error={errors.title}>
          <input
            value={form.title}
            maxLength={MAX_COMMENT_TITLE}
            onChange={(event) => setForm((current) => ({ ...current, title: event.target.value }))}
          />
        </Field>
        <Field label="Tekst" error={errors.text}>
          <textarea
            rows={4}
            value={form.text}
            maxLength={MAX_COMMENT_TEXT}
            onChange={(event) => setForm((current) => ({ ...current, text: event.target.value }))}
          />
        </Field>
        <Field label="Slika sa staze (opciono, JPG/PNG do 5 MB)" error={errors.image}>
          <input
            key={fileKey}
            type="file"
            accept={IMAGE_ACCEPT}
            onChange={(event) => setImage(event.target.files?.[0] ?? null)}
          />
        </Field>
        {message && <p className={message.ok ? 'ok form-message' : 'bad form-message'}>{message.text}</p>}
        <button type="submit" className="primary" disabled={sending}>
          {sending ? 'Slanje…' : 'Objavi komentar'}
        </button>
      </form>

      {loadError && <p className="bad">{loadError}</p>}
      {!comments && !loadError && <p className="muted">Učitavanje komentara…</p>}
      {comments && comments.length === 0 && <p className="muted">Još nema komentara.</p>}
      {comments && comments.length > 0 && (
        <ul className="comment-list">
          {comments.map((comment) => (
            <CommentItem key={comment.id} comment={comment} />
          ))}
        </ul>
      )}
    </section>
  )
}
