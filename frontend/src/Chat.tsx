import { useEffect, useRef, useState } from 'react'
import type { FormEvent } from 'react'
import type { Message } from './api'
import CorrectionCard from './CorrectionCard'

type Props = {
  active: number | null
  messages: Message[]
  busy: boolean
  correcting: ReadonlySet<number>
  onStart: () => void
  onSend: (content: string) => Promise<boolean>
  onCorrect: (id: number) => void
}

export default function Chat({ active, messages, busy, correcting, onStart, onSend, onCorrect }: Props) {
  const [draft, setDraft] = useState('')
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
          <div className="bubble"><small>{message.role === 'user' ? 'YOU' : 'LANGUAGE COACH'}</small><p>{message.content}</p></div>
          {message.role === 'user' && (message.correction
            ? <CorrectionCard correction={message.correction} />
            : correcting.has(message.id)
              ? <p className="typing">Checking your English…</p>
              : <button className="link" onClick={() => onCorrect(message.id)}>Check this message</button>)}
        </div>
      </article>)}
      {busy && <p className="typing">Your coach is preparing a response… The first reply can take a minute or two while a local model loads.</p>}
      <div ref={end} />
    </div>
    <form className="composer" onSubmit={send}>
      <textarea value={draft} onChange={event => setDraft(event.target.value)} aria-label="Your message"
        placeholder="Write in English… German words are okay too" rows={3} />
      <div><small>Corrections appear below your message.</small>
        <button className="primary" disabled={busy || !draft.trim()}>Send message ↑</button></div>
    </form>
  </>
}
