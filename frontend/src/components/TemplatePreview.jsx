import { formatParams, useTemplatePreview } from '../lib/useTemplatePreview.js'
import { MathText } from './TeX.jsx'

const LETTERS = 'ABCDEFGHIJ'

/** Khung xem trước đề (tính @...@, dọn biểu thức trên máy chủ) kèm bộ tham số đã bốc và lỗi nếu có. */
export default function TemplatePreview({ draft, seed, columns = 1 }) {
  const { data, error, loading } = useTemplatePreview(draft, seed)
  return (
    <div className="stack-sm" aria-busy={loading}>
      <div className="katex-preview" style={{ fontSize: 'var(--fs-20)', textAlign: 'center', opacity: loading || error ? 0.55 : 1 }} aria-live="polite">
        {data ? <MathText text={data.statement} block /> : <span className="small muted">{loading ? 'Đang tính…' : ''}</span>}
      </div>
      {data?.choices?.length > 0 && (
        <div className="choices" style={{ '--cols': columns }}>
          {data.choices.map((c, i) => (
            <div key={i} className="choice">
              <span className="choice__letter">{LETTERS[i]}</span>
              <MathText text={c} plain />
            </div>
          ))}
        </div>
      )}
      {error ? (
        <div className="notice notice--error" role="alert">
          <span>{error}</span>
        </div>
      ) : (
        data && Object.keys(data.params).length > 0 && (
          <span className="small muted">
            Đã bốc ngẫu nhiên: <code>{formatParams(data.params)}</code>
          </span>
        )
      )}
    </div>
  )
}
