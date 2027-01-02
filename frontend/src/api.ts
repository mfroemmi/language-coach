export type Word = {
  id: number; english: string; german: string; description: string; example: string; word_type: string; source: string
  created_at: string; stage: number; review_count: number; due_at: string
  knowledge: 'new' | 'learning' | 'known'; is_due: boolean
}
export type WordInput = Pick<Word, 'english' | 'german' | 'description' | 'example' | 'word_type'>
export type LookupResult = WordInput & { is_saved: boolean }
export type Rating = 'again' | 'hard' | 'good' | 'easy'
export type CorrectionItem = {
  id: number; kind: 'error' | 'style'; category: string; original: string; corrected: string
  explanation: string; rule: string
}
export type Correction = {
  id: number; message_id: number; original_text: string; corrected_text: string; alternatives: string[]
  positives: string[]; items: CorrectionItem[]; vocabulary: Word[]; created_at: string
}
export type Message = { id: number; role: string; content: string; created_at: string; correction: Correction | null }
export type ConversationSummary = { id: number; title: string; created_at: string; updated_at: string; message_count: number }
export type ConversationTitle = Pick<ConversationSummary, 'id' | 'title' | 'updated_at'>
export type Conversation = Omit<ConversationSummary, 'message_count'> & { messages: Message[] }
export type MessageExchange = { user_message: Message; assistant_message: Message }
export type ImportResult = { status: string; message: string }

async function request(path: string, init?: RequestInit): Promise<Response> {
  let response: Response
  try {
    response = await fetch(path, init)
  } catch {
    throw new Error('Language Coach is not reachable. Please check that it is running and that you are in the same network.')
  }
  if (!response.ok) {
    const body = await response.json().catch(() => null)
    // Validation errors come as a list, for example for a text that is too long.
    const detail = Array.isArray(body?.detail) ? body.detail[0]?.msg : body?.detail
    throw new Error(typeof detail === 'string' ? detail : `Request failed (${response.status})`)
  }
  return response
}

async function requestJson<T>(path: string, init?: RequestInit): Promise<T> {
  return (await request(path, init)).json() as Promise<T>
}

function sendJson<T>(method: 'POST' | 'PUT' | 'PATCH', path: string, body: unknown): Promise<T> {
  return requestJson<T>(path, { method, headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) })
}

export const errorText = (err: unknown) => (err instanceof Error ? err.message : 'Request failed')

export const listConversations = () => requestJson<ConversationSummary[]>('/api/conversations')
export const getConversation = (id: number) => requestJson<Conversation>(`/api/conversations/${id}`)
export const createConversation = () => sendJson<Conversation>('POST', '/api/conversations', {})
export const renameConversation = (id: number, title: string) =>
  sendJson<ConversationTitle>('PATCH', `/api/conversations/${id}`, { title })
// Names the conversation after its topic, unless it already has its own title.
export const ensureTitle = (id: number) => requestJson<ConversationTitle>(`/api/conversations/${id}/title`, { method: 'POST' })
export const sendMessage = (id: number, content: string) =>
  sendJson<MessageExchange>('POST', `/api/conversations/${id}/messages`, { content })

export const correctMessage = (id: number) => requestJson<Correction>(`/api/messages/${id}/correction`, { method: 'POST' })
export const listCorrections = () => requestJson<Correction[]>('/api/corrections')

export const listWords = () => requestJson<Word[]>('/api/vocabulary')
export const listDueWords = () => requestJson<Word[]>('/api/vocabulary?due=true')
// Explains a word, if possible as used in the sentence. Nothing is saved yet.
export const lookUpWord = (term: string, sentence = '') =>
  sendJson<LookupResult>('POST', '/api/vocabulary/lookup', { term, sentence })
export const createWord = (word: WordInput) => sendJson<Word>('POST', '/api/vocabulary', word)
export const updateWord = (id: number, word: WordInput) => sendJson<Word>('PUT', `/api/vocabulary/${id}`, word)
export const deleteWord = async (id: number) => { await request(`/api/vocabulary/${id}`, { method: 'DELETE' }) }
export const reviewWord = (id: number, rating: Rating) => sendJson<Word>('POST', `/api/vocabulary/${id}/review`, { rating })

// A plain download link: phones then offer to open the file with Anki.
export const ANKI_EXPORT_URL = '/api/vocabulary/anki'

export type AnkiStatus = { enabled: boolean; pending: number; problem: string }
export const getAnkiStatus = () => requestJson<AnkiStatus>('/api/vocabulary/anki/status')

export const exportProject = async () => (await request('/api/project/export')).blob()

export function importProject(file: File): Promise<ImportResult> {
  const form = new FormData()
  form.append('file', file)
  return requestJson<ImportResult>('/api/project/import', { method: 'POST', body: form })
}
