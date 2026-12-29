import { useEffect, useRef, useState } from 'react'
import type { FormEvent } from 'react'
import type { Message } from './api'
import CorrectionCard from './CorrectionCard'
import LookupText from './LookupText'
import type { LookupTarget } from './LookupText'
import WordLookup from './WordLookup'

type Props = {
  active: number | null
  messages: Message[]
  busy: boolean
  correcting: ReadonlySet<number>
  failed: Readonly<Record<number, string>>
  onStart: () => void
  onSend: (content: string) => Promise<boolean>
  onCorrect: (id: number) => void
  onWordSaved: () => void
}

export default function Chat({ active, messages, busy, correcting, failed, onStart, onSend, onCorrect, onWordSaved }: Props) {
  const [draft, setDraft] = useState('')
  const [lookup, setLookup] = useState<LookupTarget | null>(null)
  useEffect(() => { setLookup(null) }, [active])
  const lastAnswer = [...messages].reverse().find(message => message.role === 'assistant')?.id
  const end = useRef<HTMLDivElement>(null)
  useEffect(() => { end.current?.scrollIntoView({ block: 'nearest' }) }, [messages.length, busy])

  async function send(event: FormEvent) {
    event.preventDefault()
    const content = draft.trim()
    if (!content || busy) return
    setDraft('')
    if (!await onSend(content)) setDraft(content)
  }

  if (active === null) return <div className="welcome">
    <div className="spark">✦</div>
    <h2>Make English part of your everyday life.</h2>
    <p>Talk about anything that interests you. Your coach will help you improve along the way.</p>
    <button className="primary" onClick={onStart}>Start a conversation</button>
  </div>

  return <>
    <div className="messages">
      {messages.map(message => <article className={'message ' + message.role} key={message.id}>
        <div className="avatar">{message.role === 'user' ? 'You' : 'AI'}</div>
        <div className="content">
          <div className="bubble"><small>{message.role === 'user' ? 'YOU' : 'LANGUAGE COACH'}</small>
            {message.role === 'user' ? <p>{message.content}</p> : <LookupText text={message.content} onPick={setLookup} />}
            {message.id === lastAnswer && <p className="hint">Tap a word to see what it means.</p>}</div>
          {message.role === 'user' && (message.correction
            ? <CorrectionCard correction={message.correction} />
            : correcting.has(message.id)
              ? <p className="typing">Checking your English…</p>
              : failed[message.id]
              ? <p className="failed" role="status">The correction did not work this time. You can keep writing.
                  <small>{failed[message.id]}</small>
                  <button className="link" onClick={() => onCorrect(message.id)}>Try again</button></p>
              : <button className="link" onClick={() => onCorrect(message.id)}>Check this message</button>)}
        </div>
      </article>)}
      {busy && <p className="typing">Your coach is preparing a response… The first reply can take a minute or two while a local model loads.</p>}
      <div ref={end} />
    </div>
    {lookup && <WordLookup target={lookup} onSaved={onWordSaved} onClose={() => setLookup(null)} />}
    <form className="composer" onSubmit={send}>
      <textarea value={draft} onChange={event => setDraft(event.target.value)} aria-label="Your message"
        placeholder="Write in English… German words are okay too" rows={3} />
      <div><small>Corrections appear below your message.</small>
        <button className="primary" disabled={busy || !draft.trim()}>Send message ↑</button></div>
    </form>
  </>
}
