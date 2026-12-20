import { useState, type FormEvent } from 'react'
import { api, ApiError } from '../../services/api'
import { errorText, type Copy } from '../../services/copy'
import { savedTickets } from '../../services/storage'
import type { ComplaintPublic } from '../../types/api'
import { Dialog } from '../shared/Dialog'

interface Props {
  copy: Copy
  onFound: (ticket: ComplaintPublic) => void
  onClose: () => void
}

export function TrackDialog({ copy, onFound, onClose }: Props) {
  const [code, setCode] = useState('')
  const [loading, setLoading] = useState(false)
  const [errorCode, setErrorCode] = useState<string | null>(null)
  const saved = savedTickets()

  async function find(ticketCode: string) {
    if (!ticketCode.trim() || loading) return
    setLoading(true)
    setErrorCode(null)
    try {
      onFound(await api.complaint(ticketCode.trim()))
    } catch (error) {
      setErrorCode(error instanceof ApiError ? error.code : 'server_error')
      setLoading(false)
    }
  }

  function submit(event: FormEvent) {
    event.preventDefault()
    void find(code)
  }

  return (
    <Dialog title={copy.trackTitle} closeLabel={copy.close} onClose={onClose}>
      <form onSubmit={submit}>
        <label htmlFor="ticket" className="mb-1 block">
          {copy.trackLabel}
        </label>
        <div className="flex gap-3">
          <input
            id="ticket"
            value={code}
            onChange={(event) => setCode(event.target.value)}
            placeholder="MM-4K7R2X"
            maxLength={40}
            autoComplete="off"
            autoCapitalize="characters"
            className="min-h-12 min-w-0 flex-1 rounded-md border border-ink-soft px-3 text-lg"
          />
          <button
            type="submit"
            disabled={loading || !code.trim()}
            className="min-h-12 rounded-md bg-enamel px-5 font-semibold text-white hover:bg-enamel-deep disabled:opacity-60"
          >
            {copy.trackButton}
          </button>
        </div>
      </form>
      {loading && <p className="mt-3">{copy.processing}</p>}
      {errorCode && (
        <p role="alert" className="mt-3 rounded-md bg-mirchi-pale px-3 py-2 text-mirchi">
          {errorText(copy, errorCode)}
        </p>
      )}
      {saved.length > 0 && (
        <div className="mt-5">
          <h3 className="mb-2">{copy.yourTickets}</h3>
          <ul className="flex flex-wrap gap-2">
            {saved.map((ticketCode) => (
              <li key={ticketCode}>
                <button
                  type="button"
                  onClick={() => find(ticketCode)}
                  disabled={loading}
                  className="min-h-11 bg-coupon px-4 font-semibold hover:bg-coupon-line disabled:opacity-60"
                >
                  {ticketCode}
                </button>
              </li>
            ))}
          </ul>
        </div>
      )}
    </Dialog>
  )
}
