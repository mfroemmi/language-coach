import { useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import * as api from './api'
import type { AnkiStatus, Rating, Word, WordInput } from './api'

const WORD_TYPES = ['noun', 'verb', 'adjective', 'adverb', 'preposition', 'phrase', 'idiom', 'other']
const RATINGS: { rating: Rating; text: string }[] = [
  { rating: 'again', text: 'Forgot it' }, { rating: 'hard', text: 'Hard' },
  { rating: 'good', text: 'Good' }, { rating: 'easy', text: 'Easy' }]
const EMPTY: WordInput = { english: '', german: '', description: '', example: '', word_type: 'noun' }

type Props = { onError: (err: unknown) => void; onSuccess: () => void; onChange: () => void }

export default function Vocabulary({ onError, onSuccess, onChange }: Props) {
  const [words, setWords] = useState<Word[] | null>(null)
  const [queue, setQueue] = useState<Word[]>([])
  const [reviewing, setReviewing] = useState(false)
  const [editing, setEditing] = useState<Word | 'new' | null>(null)
  // Changes after each new word so that the form starts empty again.
  const [added, setAdded] = useState(0)
  const [search, setSearch] = useState('')
  const [anki, setAnki] = useState<AnkiStatus | null>(null)

  async function reload() {
    setWords(await api.listWords())
    onChange()
  }
  useEffect(() => { reload().catch(onError) }, [])
  // The transfer runs in the background. Its status is only extra information, so errors stay silent.
  useEffect(() => {
    const check = () => { api.getAnkiStatus().then(setAnki).catch(() => {}) }
    check()
    const timer = setInterval(check, 10000)
    return () => clearInterval(timer)
  }, [words])

  async function run(action: () => Promise<unknown>) {
    try { await action(); onSuccess(); await reload(); return true } catch (err) { onError(err); return false }
  }
  async function startReview() {
    try {
      const due = await api.listDueWords()
      setQueue(due)
      setReviewing(due.length > 0)
    } catch (err) { onError(err) }
  }
  async function rate(rating: Rating) {
    if (!await run(() => api.reviewWord(queue[0].id, rating))) return
    setQueue(queue.slice(1))
    setReviewing(queue.length > 1)
  }
  async function save(input: WordInput) {
    const target = editing
    if (target && target !== 'new') {
      if (await run(() => api.updateWord(target.id, input))) setEditing(null)
    } else if (await run(() => api.createWord(input))) setAdded(current => current + 1)
  }
  function remove(word: Word) {
    if (confirm(`Delete "${word.english}" and its learning progress?`)) run(() => api.deleteWord(word.id))
  }

  if (!words) return null
  if (reviewing) return <Review key={queue[0].id} word={queue[0]} left={queue.length} onRate={rate} onStop={() => setReviewing(false)} />

  const due = words.filter(word => word.is_due).length
  const term = search.trim().toLowerCase()
  const visible = words.filter(word => (word.english + '\n' + word.german).toLowerCase().includes(term))
  return <div className="page">
    <div className="page-head">
      <p>{words.length} {words.length === 1 ? 'word' : 'words'} · {due} to review</p>
      <button className="primary" disabled={!due} onClick={startReview}>Review now</button>
      <button className="secondary" onClick={() => setEditing('new')}>Add word</button>
      {words.length > 0 && <a className="secondary" href={api.ANKI_EXPORT_URL} download="language-coach.apkg">Export to Anki</a>}
    </div>
    {anki?.enabled && <p className="anki-status">{ankiText(anki)}</p>}
    {editing && <WordForm key={editing === 'new' ? `new-${added}` : editing.id} initial={editing === 'new' ? EMPTY : editing}
      onError={onError} onSuccess={onSuccess} onSave={save} onCancel={() => setEditing(null)} />}
    {words.length === 0
      ? <p className="empty">No words yet. German words you use in the chat are saved here automatically. You can also tap a word in the coach's messages.</p>
      : <input className="search" type="search" placeholder="Search words" aria-label="Search words" value={search}
          onChange={event => setSearch(event.target.value)} />}
    <ul className="words">{visible.map(word => <li key={word.id}>
      <div><strong>{word.english}</strong> <em>{word.word_type}</em>
        <p lang="de">{word.german}</p>{word.description && <p>{word.description}</p>}{word.example && <p className="example">{word.example}</p>}</div>
      <div className="word-side"><span className={'badge ' + word.knowledge}>{word.knowledge}</span>
        <small>{word.is_due ? 'Review now' : 'Next: ' + new Date(word.due_at).toLocaleDateString('en-GB')}</small>
        <small>Added {new Date(word.created_at).toLocaleDateString('en-GB')}</small>
        <span><button className="link" onClick={() => setEditing(word)}>Edit</button> <button className="link" onClick={() => remove(word)}>Delete</button></span></div>
    </li>)}</ul>
  </div>
}

function ankiText({ pending, problem }: AnkiStatus) {
  if (pending) return `Anki: ${pending} ${pending === 1 ? 'word is' : 'words are'} waiting to be sent. ${problem}`
  return problem ? `Anki: ${problem}` : 'Anki: all words have been sent.'
}

function Review({ word, left, onRate, onStop }: { word: Word; left: number; onRate: (rating: Rating) => Promise<void>; onStop: () => void }) {
  const [shown, setShown] = useState(false)
  const [saving, setSaving] = useState(false)
  async function rate(rating: Rating) {
    setSaving(true)
    await onRate(rating)
    setSaving(false)
  }
  return <div className="review">
    <small>{left} {left === 1 ? 'word' : 'words'} left</small>
    <p>What is this in English?</p>
    <h2 lang="de">{word.german}</h2>
    {shown
      ? <><h2 className="answer">{word.english}</h2>{word.description && <p>{word.description}</p>}{word.example && <p className="example">{word.example}</p>}
          <div className="ratings">{RATINGS.map(({ rating, text }) =>
            <button key={rating} className="secondary" disabled={saving} onClick={() => rate(rating)}>{text}</button>)}</div></>
      : <button className="primary" onClick={() => setShown(true)}>Show answer</button>}
    <button className="link" onClick={onStop}>Stop review</button>
  </div>
}

type FormProps = {
  initial: WordInput
  onError: (err: unknown) => void
  onSuccess: () => void
  onSave: (word: WordInput) => Promise<void>
  onCancel: () => void
}

function WordForm({ initial, onError, onSuccess, onSave, onCancel }: FormProps) {
  const [word, setWord] = useState<WordInput>({
    english: initial.english, german: initial.german, description: initial.description,
    example: initial.example, word_type: initial.word_type })
  const [state, setState] = useState<'idle' | 'searching' | 'saving'>('idle')
  const [known, setKnown] = useState(false)
  const [filled, setFilled] = useState(false)
  const complete = word.german.trim() !== ''
  const change = (part: Partial<WordInput>) => setWord({ ...word, ...part })
  function changeEnglish(english: string) {
    // Looked up details belong to the previous word.
    setWord(filled ? { ...EMPTY, english } : { ...word, english })
    setFilled(false)
    setKnown(false)
  }

  async function lookUp() {
    setState('searching')
    try {
      const { is_saved, ...result } = await api.lookUpWord(word.english)
      setWord(result)
      setFilled(true)
      onSuccess()
      setKnown(is_saved && initial.english === '')
    } catch (err) { onError(err) } finally { setState('idle') }
  }
  // Enter first looks the word up; once there is a translation, it saves.
  async function submit(event: FormEvent) {
    event.preventDefault()
    if (!complete) return lookUp()
    setState('saving')
    await onSave(word)
    setState('idle')
  }
  return <form className="word-form" onSubmit={submit}>
    <fieldset disabled={state !== 'idle'}>
      <label className="wide">English word or phrase<input autoFocus required maxLength={complete ? 200 : 100} autoCapitalize="none" value={word.english}
        placeholder="e.g. reluctant" onChange={event => changeEnglish(event.target.value)} /></label>
      <label className="wide">German<input maxLength={200} value={word.german} placeholder="Leave empty to fill in everything automatically"
        onChange={event => change({ german: event.target.value })} /></label>
      {complete && <>
        <label className="wide">Description<input maxLength={1000} value={word.description} onChange={event => change({ description: event.target.value })} /></label>
        <label>Example<input maxLength={1000} value={word.example} onChange={event => change({ example: event.target.value })} /></label>
        <label>Type<select value={word.word_type} onChange={event => change({ word_type: event.target.value })}>
          {WORD_TYPES.map(type => <option key={type}>{type}</option>)}</select></label>
      </>}
      {known && <p className="wide">This word is already in your vocabulary.</p>}
      <div className="wide">
        <button className="primary" disabled={known}>{state === 'searching' ? 'Looking it up…' : complete ? 'Save' : 'Look up'}</button>
        {complete && <button type="button" className="link" disabled={!word.english.trim()} onClick={lookUp}>Look up again</button>}
        <button type="button" className="link" onClick={onCancel}>Close</button>
      </div>
    </fieldset>
  </form>
}
