import { useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import * as api from './api'
import type { Rating, Word, WordInput } from './api'

const WORD_TYPES = ['noun', 'verb', 'adjective', 'adverb', 'preposition', 'phrase', 'idiom', 'other']
const RATINGS: { rating: Rating; text: string }[] = [
  { rating: 'again', text: 'Forgot it' }, { rating: 'hard', text: 'Hard' },
  { rating: 'good', text: 'Good' }, { rating: 'easy', text: 'Easy' }]
const EMPTY: WordInput = { english: '', german: '', example: '', word_type: 'noun' }

type Props = { onError: (err: unknown) => void; onChange: () => void }

export default function Vocabulary({ onError, onChange }: Props) {
  const [words, setWords] = useState<Word[] | null>(null)
  const [queue, setQueue] = useState<Word[]>([])
  const [reviewing, setReviewing] = useState(false)
  const [editing, setEditing] = useState<Word | 'new' | null>(null)
  const [search, setSearch] = useState('')

  async function reload() {
    setWords(await api.listWords())
    onChange()
  }
  useEffect(() => { reload().catch(onError) }, [])

  async function run(action: () => Promise<unknown>) {
    try { await action(); await reload(); return true } catch (err) { onError(err); return false }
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
    if (await run(() => target && target !== 'new' ? api.updateWord(target.id, input) : api.createWord(input))) setEditing(null)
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
    </div>
    {editing && <WordForm key={editing === 'new' ? 'new' : editing.id} initial={editing === 'new' ? EMPTY : editing}
      onSave={save} onCancel={() => setEditing(null)} />}
    {words.length === 0
      ? <p className="empty">No words yet. German words you use in the chat are saved here automatically.</p>
      : <input className="search" type="search" placeholder="Search words" aria-label="Search words" value={search}
          onChange={event => setSearch(event.target.value)} />}
    <ul className="words">{visible.map(word => <li key={word.id}>
      <div><strong>{word.english}</strong> <em>{word.word_type}</em>
        <p lang="de">{word.german}</p>{word.example && <p className="example">{word.example}</p>}</div>
      <div className="word-side"><span className={'badge ' + word.knowledge}>{word.knowledge}</span>
        <small>{word.is_due ? 'Review now' : 'Next: ' + new Date(word.due_at).toLocaleDateString('en-GB')}</small>
        <small>Added {new Date(word.created_at).toLocaleDateString('en-GB')}</small>
        <span><button className="link" onClick={() => setEditing(word)}>Edit</button> <button className="link" onClick={() => remove(word)}>Delete</button></span></div>
    </li>)}</ul>
  </div>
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
      ? <><h2 className="answer">{word.english}</h2>{word.example && <p className="example">{word.example}</p>}
          <div className="ratings">{RATINGS.map(({ rating, text }) =>
            <button key={rating} className="secondary" disabled={saving} onClick={() => rate(rating)}>{text}</button>)}</div></>
      : <button className="primary" onClick={() => setShown(true)}>Show answer</button>}
    <button className="link" onClick={onStop}>Stop review</button>
  </div>
}

function WordForm({ initial, onSave, onCancel }: { initial: WordInput; onSave: (word: WordInput) => Promise<void>; onCancel: () => void }) {
  const [word, setWord] = useState<WordInput>({
    english: initial.english, german: initial.german, example: initial.example, word_type: initial.word_type })
  const [saving, setSaving] = useState(false)
  const change = (part: Partial<WordInput>) => setWord({ ...word, ...part })
  async function submit(event: FormEvent) {
    event.preventDefault()
    setSaving(true)
    await onSave(word)
    setSaving(false)
  }
  return <form className="word-form" onSubmit={submit}>
    <label>English<input required maxLength={200} value={word.english} onChange={event => change({ english: event.target.value })} /></label>
    <label>German<input required maxLength={200} value={word.german} onChange={event => change({ german: event.target.value })} /></label>
    <label>Type<select value={word.word_type} onChange={event => change({ word_type: event.target.value })}>
      {WORD_TYPES.map(type => <option key={type}>{type}</option>)}</select></label>
    <label className="wide">Example<input maxLength={1000} value={word.example} onChange={event => change({ example: event.target.value })} /></label>
    <div><button className="primary" disabled={saving}>Save</button> <button type="button" className="link" onClick={onCancel}>Cancel</button></div>
  </form>
}
