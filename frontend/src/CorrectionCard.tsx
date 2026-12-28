import type { Correction, CorrectionItem } from './api'

const label = (category: string) => category.replace('_', ' ')

function Items({ items }: { items: CorrectionItem[] }) {
  return <ul>{items.map(item => <li key={item.id}>
    <p><del>{item.original}</del> → <ins>{item.corrected}</ins>{item.kind === 'error' && <em>{label(item.category)}</em>}</p>
    {item.explanation && <p lang="de">{item.explanation}</p>}
    {item.rule && <p className="rule">Rule: {item.rule}</p>}
  </li>)}</ul>
}

export default function CorrectionCard({ correction, showOriginal = false }: { correction: Correction; showOriginal?: boolean }) {
  const errors = correction.items.filter(item => item.kind === 'error')
  const style = correction.items.filter(item => item.kind === 'style')
  return <section className={errors.length ? 'correction has-errors' : 'correction'} aria-label="Correction">
    <h3>{errors.length ? `Correction · ${errors.length} ${errors.length === 1 ? 'mistake' : 'mistakes'}` : '✓ No mistakes found'}</h3>
    {showOriginal && <p className="original">{correction.original_text}</p>}
    {errors.length > 0 && <><p className="corrected">{correction.corrected_text}</p><Items items={errors} /></>}
    {correction.positives.length > 0 && <><h4>Well done</h4><ul>{correction.positives.map(text => <li key={text}>{text}</li>)}</ul></>}
    {(style.length > 0 || correction.alternatives.length > 0) && <details>
      <summary>More natural ways to say it (optional)</summary>
      {style.length > 0 && <Items items={style} />}
      {correction.alternatives.length > 0 && <ul>{correction.alternatives.map(text => <li key={text}>{text}</li>)}</ul>}
    </details>}
    {correction.vocabulary.length > 0 && <><h4>Saved to your vocabulary</h4>
      <p className="chips">{correction.vocabulary.map(word => <span key={word.id}><b>{word.english}</b> – {word.german}</span>)}</p></>}
  </section>
}
