import { useEffect, useState } from 'react'
import type { ChangeEvent } from 'react'
import * as api from './api'
import type { ConversationSummary, ConversationTitle, Message } from './api'
import Chat from './Chat'
import Corrections from './Corrections'
import Vocabulary from './Vocabulary'

type View = 'chat' | 'vocabulary' | 'corrections'
const TITLES: Record<View, string> = { chat: 'Conversation', vocabulary: 'Vocabulary', corrections: 'Corrections' }

export default function App() {
  const [view, setView] = useState<View>('chat')
  const [items, setItems] = useState<ConversationSummary[]>([])
  const [active, setActive] = useState<number | null>(null)
  const [messages, setMessages] = useState<Message[]>([])
  const [correcting, setCorrecting] = useState<ReadonlySet<number>>(new Set())
  const [failed, setFailed] = useState<Readonly<Record<number, string>>>({})
  const [dueCount, setDueCount] = useState(0)
  const [busy, setBusy] = useState(false)
  const [notice, setNotice] = useState('')
  // Only matters on small screens, where the sidebar is a drawer.
  const [menuOpen, setMenuOpen] = useState(false)
  // Changes after an import so that open pages load the new data.
  const [dataVersion, setDataVersion] = useState(0)

  const activeItem = view === 'chat' ? items.find(item => item.id === active) : undefined
  const showError = (err: unknown) => setNotice(api.errorText(err))
  const refresh = async () => setItems(await api.listConversations())
  const refreshDue = () => { api.listDueWords().then(words => setDueCount(words.length)).catch(showError) }
  useEffect(() => { refresh().catch(showError); refreshDue() }, [])
  useEffect(() => {
    if (!menuOpen) return
    const close = (event: KeyboardEvent) => { if (event.key === 'Escape') setMenuOpen(false) }
    window.addEventListener('keydown', close)
    return () => window.removeEventListener('keydown', close)
  }, [menuOpen])

  function show(next: View) { setNotice(''); setMenuOpen(false); setView(next) }

  async function open(id: number) {
    if (busy) return
    show('chat')
    try {
      const conversation = await api.getConversation(id)
      setActive(id)
      setMessages(conversation.messages)
      if (conversation.messages.length) void nameConversation(id)
    } catch (err) { showError(err) }
  }

  async function create() {
    if (busy) return
    show('chat')
    try {
      const conversation = await api.createConversation()
      setActive(conversation.id)
      setMessages([])
      await refresh()
    } catch (err) { showError(err) }
  }

  const setTitle = ({ id, title }: ConversationTitle) =>
    setItems(current => current.map(item => item.id === id ? { ...item, title } : item))

  async function nameConversation(id: number) {
    // Only a convenience: without a title now, the next message or visit tries again.
    try { setTitle(await api.ensureTitle(id)) } catch { /* keep the default title */ }
  }

  async function rename() {
    if (!activeItem) return
    const title = prompt('Conversation title', activeItem.title)?.trim()
    if (!title || title === activeItem.title) return
    setNotice('')
    try { setTitle(await api.renameConversation(activeItem.id, title.slice(0, 200))) } catch (err) { showError(err) }
  }

  async function correct(id: number) {
    setCorrecting(current => new Set(current).add(id))
    setFailed(({ [id]: _, ...others }) => others)
    try {
      const correction = await api.correctMessage(id)
      setMessages(current => current.map(m => m.id === id && m.content === correction.original_text ? { ...m, correction } : m))
      if (correction.vocabulary.length) refreshDue()
    } catch (err) {
      // The conversation goes on without it, so the message only appears next to the text.
      setFailed(current => ({ ...current, [id]: api.errorText(err) }))
    } finally {
      setCorrecting(current => { const next = new Set(current); next.delete(id); return next })
    }
  }

  async function send(content: string): Promise<boolean> {
    if (active === null) return false
    setBusy(true)
    setNotice('')
    try {
      const exchange = await api.sendMessage(active, content)
      setMessages(current => [...current, exchange.user_message, exchange.assistant_message])
      // The answer is visible right away; the correction follows separately.
      void correct(exchange.user_message.id).then(() => nameConversation(active))
      refresh().catch(showError)
      return true
    } catch (err) { showError(err); return false } finally { setBusy(false) }
  }

  async function exportZip() {
    setMenuOpen(false)
    setNotice('')
    try {
      const url = URL.createObjectURL(await api.exportProject())
      const link = document.createElement('a')
      link.href = url
      link.download = 'language-coach-backup.zip'
      link.click()
      URL.revokeObjectURL(url)
    } catch (err) { showError(err) }
  }

  async function importZip(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0]
    event.target.value = ''
    if (!file || busy) return
    setMenuOpen(false)
    if (!confirm('The import replaces all current data. Your current data is backed up automatically first. Continue?')) return
    setBusy(true)
    setNotice('')
    try {
      const result = await api.importProject(file)
      setActive(null)
      setMessages([])
      setFailed({})
      setDataVersion(current => current + 1)
      setNotice(result.message)
      refreshDue()
      await refresh()
    } catch (err) { showError(err) } finally { setBusy(false) }
  }

  return <main className="shell">
    {menuOpen && <button className="backdrop" aria-label="Close menu" onClick={() => setMenuOpen(false)} />}
    <aside id="menu" className={menuOpen ? 'sidebar open' : 'sidebar'}>
      <div className="brand"><b>L</b><div><strong>Language Coach</strong><small>Personal English trainer</small></div></div>
      <button className="primary full" onClick={create}>＋ New conversation</button>
      <label className="section-label">YOUR CONVERSATIONS</label>
      <nav aria-label="Conversations">{items.map(item => <button className={view === 'chat' && active === item.id ? 'selected' : ''}
        key={item.id} onClick={() => open(item.id)}>{item.title}<small>{item.message_count} messages</small></button>)}</nav>
      <div className="tools">
        <button onClick={exportZip}>Export project ZIP</button>
        <label className="file-button">Import project ZIP<input type="file" accept=".zip" onChange={importZip} /></label>
        <small>Data stays on the computer running Language Coach.</small>
      </div>
    </aside>
    <section className="main">
      <header>
        <button className="menu-button" aria-label="Open menu" aria-expanded={menuOpen} aria-controls="menu" onClick={() => setMenuOpen(true)}>☰</button>
        <h1 title={activeItem?.title}>{activeItem?.title ?? TITLES[view]}</h1>
        {activeItem && <button className="link" onClick={rename}>Rename</button>}
        <div className="tabs">{(Object.keys(TITLES) as View[]).map(key => <button key={key} aria-current={view === key ? 'page' : undefined}
          onClick={() => show(key)}>{TITLES[key]}{key === 'vocabulary' && dueCount > 0 && <span>{dueCount}</span>}</button>)}</div>
      </header>
      <section className="chat">
        {/* The chat stays mounted so that a draft survives a look at other pages. */}
        <div className="view" hidden={view !== 'chat'}>
          <Chat active={active} messages={messages} busy={busy} correcting={correcting} failed={failed} onStart={create} onSend={send} onCorrect={correct} onWordSaved={refreshDue} />
        </div>
        {view === 'vocabulary' && <Vocabulary key={dataVersion} onError={showError} onSuccess={() => setNotice('')} onChange={refreshDue} />}
        {view === 'corrections' && <Corrections key={dataVersion} onError={showError} />}
        {notice && <p className="notice" role="status">{notice}</p>}
      </section>
    </section>
  </main>
}
