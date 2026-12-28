import { useEffect, useState } from 'react'
import * as api from './api'
import type { Correction } from './api'
import CorrectionCard from './CorrectionCard'

export default function Corrections({ onError }: { onError: (err: unknown) => void }) {
  const [corrections, setCorrections] = useState<Correction[] | null>(null)
  const [onlyErrors, setOnlyErrors] = useState(true)
  useEffect(() => { api.listCorrections().then(setCorrections).catch(onError) }, [])

  if (!corrections) return null
  const visible = onlyErrors ? corrections.filter(c => c.items.some(item => item.kind === 'error')) : corrections
  return <div className="page">
    <div className="page-head"><p>Your latest corrected messages.</p>
      <label><input type="checkbox" checked={onlyErrors} onChange={event => setOnlyErrors(event.target.checked)} /> Only with mistakes</label></div>
    {visible.length === 0 && <p className="empty">Nothing here yet. Corrections appear when you chat with your coach.</p>}
    {visible.map(correction => <CorrectionCard key={correction.id} correction={correction} showOriginal />)}
  </div>
}
