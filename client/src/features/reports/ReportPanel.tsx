import { useEffect, useState } from 'react'
import { readApiError } from '../../api/auth'
import { REPORT_READY_EVENT, downloadReport, getReport, requestReport, type Report } from '../../api/reports'
import { useSocketEvent } from '../../socket/useSocketEvent'

const CHECK_MS = 5_000 // provera stanja ako događaj ne stigne
const SLOW_MS = 30_000

/** Deo admin panela: traži PDF izveštaj, čeka da ga worker napravi i preuzima ga. */
export default function ReportPanel() {
  const [report, setReport] = useState<Report | null>(null)
  const [busy, setBusy] = useState(false)
  const [slow, setSlow] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const pendingId = report?.status === 'PENDING' ? report.id : null

  function finished(updated: Report) {
    setReport((current) => (current?.id === updated.id ? updated : current))
  }

  useSocketEvent<Report>(REPORT_READY_EVENT, finished)

  useEffect(() => {
    if (pendingId === null) return
    setSlow(false)
    const check = setInterval(() => {
      getReport(pendingId).then(finished).catch(() => undefined) // pokušava se ponovo za 5 s
    }, CHECK_MS)
    const warning = setTimeout(() => setSlow(true), SLOW_MS)
    return () => {
      clearInterval(check)
      clearTimeout(warning)
    }
  }, [pendingId])

  async function run(action: () => Promise<void>) {
    setBusy(true)
    setError(null)
    try {
      await action()
    } catch (reason) {
      setError(readApiError(reason).message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <section>
      <h2>PDF izveštaj</h2>
      <p className="muted">Pet najbolje ocenjenih autora, najposećeniji masiv i ukupan broj prelazaka.</p>
      <div className="actions">
        <button
          type="button"
          className="primary"
          disabled={busy || pendingId !== null}
          onClick={() => void run(async () => setReport(await requestReport()))}
        >
          {pendingId !== null ? 'Izveštaj se priprema…' : 'Napravi izveštaj'}
        </button>
        {report?.status === 'READY' && (
          <button type="button" disabled={busy} onClick={() => void run(() => downloadReport(report.id))}>
            Preuzmi PDF
          </button>
        )}
      </div>
      {report?.status === 'READY' && <p className="ok">Izveštaj je spreman.</p>}
      {report?.status === 'FAILED' && <p className="bad">Izveštaj nije napravljen. Pokušajte ponovo.</p>}
      {pendingId !== null && slow && (
        <p className="muted">Priprema traje duže nego obično. Proverite da li je worker pokrenut.</p>
      )}
      {error && <p className="bad">{error}</p>}
    </section>
  )
}
