export type Message = { id:number; role:string; content:string; created_at:string }
export type Conversation = { id:number; title:string; created_at:string; updated_at:string; messages:Message[] }
export type MessageExchange = { user_message:Message; assistant_message:Message }
export type ImportResult = { status:string; message:string }

const API = 'http://127.0.0.1:8000'

async function request(path: string, init?: RequestInit): Promise<Response> {
  let response: Response
  try {
    response = await fetch(API + path, init)
  } catch {
    throw new Error('The backend is not reachable. Please check that it is running.')
  }
  if (!response.ok) {
    const body = await response.json().catch(() => null)
    throw new Error(typeof body?.detail === 'string' ? body.detail : `Request failed (${response.status})`)
  }
  return response
}

async function requestJson<T>(path: string, init?: RequestInit): Promise<T> {
  return (await request(path, init)).json() as Promise<T>
}

function postJson<T>(path: string, body: unknown): Promise<T> {
  return requestJson<T>(path, { method:'POST', headers:{ 'Content-Type':'application/json' }, body:JSON.stringify(body) })
}

export const listConversations = () => requestJson<Conversation[]>('/api/conversations')
export const getConversation = (id: number) => requestJson<Conversation>(`/api/conversations/${id}`)
export const createConversation = (title: string) => postJson<Conversation>('/api/conversations', { title })
export const sendMessage = (id: number, content: string) => postJson<MessageExchange>(`/api/conversations/${id}/messages`, { content })
export const exportProject = async () => (await request('/api/project/export')).blob()

export function importProject(file: File): Promise<ImportResult> {
  const form = new FormData()
  form.append('file', file)
  return requestJson<ImportResult>('/api/project/import', { method:'POST', body:form })
}
