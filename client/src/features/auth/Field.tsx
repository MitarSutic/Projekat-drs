import type { ReactNode } from 'react'

export const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]+$/

/** Polje forme: naslov, unos i poruka o grešci ispod. */
export function Field({ label, error, children }: { label: string; error?: string; children: ReactNode }) {
  return (
    <label className={error ? 'field has-error' : 'field'}>
      <span>{label}</span>
      {children}
      {error && <small className="bad">{error}</small>}
    </label>
  )
}
