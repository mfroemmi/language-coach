import type { MouseEvent } from 'react'

export type LookupTarget = { term: string; sentence: string; element: HTMLElement }

const WORD = /(\p{L}+(?:['’-]\p{L}+)*)/u
const MAX_TERM = 100

function sentenceAt(text: string, position: number): string {
  let end = 0
  for (const sentence of text.match(/[^.!?\n]+[.!?\n]*|[.!?\n]+/g) ?? []) {
    end += sentence.length
    if (position < end) return sentence.trim().slice(0, 1000)
  }
  return ''
}

/** Text in which every word can be tapped; selecting several words looks up the phrase. */
export default function LookupText({ text, onPick }: { text: string; onPick: (target: LookupTarget) => void }) {
  function pick(event: MouseEvent<HTMLParagraphElement>) {
    const word = (event.target as HTMLElement).closest<HTMLElement>('[data-position]')
    const selection = window.getSelection()
    const selected = selection && !selection.isCollapsed && event.currentTarget.contains(selection.anchorNode)
      && event.currentTarget.contains(selection.focusNode) ? selection.toString().trim() : ''
    const term = selected && selected.length <= MAX_TERM ? selected : word?.textContent
    if (!term) return
    onPick({ term, sentence: sentenceAt(text, word ? Number(word.dataset.position) : text.indexOf(term)),
      element: word ?? event.currentTarget })
  }
  let position = 0
  return <p className="lookup-text" onClick={pick}>{text.split(WORD).map((part, index) => {
    const start = position
    position += part.length
    return index % 2 ? <span key={start} data-position={start}>{part}</span> : part
  })}</p>
}
