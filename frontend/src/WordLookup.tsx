import { useEffect, useState } from 'react'
import * as api from './api'
import type { LookupResult } from './api'
import type { LookupTarget } from './LookupText'

type Props = { target: LookupTarget; onSaved: () => void; onClose: () => void }

/** Explains a tapped word and saves it to the vocabulary on request. */
export default function WordLookup({ target, onSaved, onClose }: Props) {
  const [word, setWord] = useState<LookupResult | null>(null)
  const [error, setError] = useState('')
  const [saving, setSaving] = useState(false)

  useEffect(() => {
    let current = true
    setWord(null)
    setError('')
    api.lookUpWord(target.term, target.sentence)
      .then(result => { if (current) setWord(result) })
      .catch(err => { if (current) setError(api.errorText(err)) })
    return () => { current = false }
  }, [target])

  // The panel takes space from the messages: keep the tapped word visible.
  useEffect(() => { target.element.scrollIntoView({ block: 'nearest' }) }, [target, word, error])

  async function save() {
    if (!word) return
    const { is_saved: _, ...input } = word
    setSaving(true)
    setError('')
    try {
      await api.createWord(input)
      setWord({ ...word, is_saved: true })
      onSaved()
    } catch (err) { setError(api.errorText(err)) } finally { setSaving(false) }
  }

  return <section className="lookup" aria-label="Dictionary" aria-live="polite">
    <button className="close" aria-label="Close dictionary" onClick={onClose}>✕</button>
    <h3>{word?.english ?? target.term}{word && <em>{word.word_type}</em>}</h3>
    {!word && !error && <p>Looking it up…</p>}
    {word && <><p className="translation" lang="de">{word.german}</p>
      {word.description && <p>{word.description}</p>}
      {word.example && <p className="example">{word.example}</p>}
      {word.is_saved
        ? <p className="saved">✓ In your vocabulary</p>
        : <button className="primary" disabled={saving} onClick={save}>Add to vocabulary</button>}</>}
    {error && <p className="error">{error}</p>}
  </section>
}
