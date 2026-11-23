import { Download, Paperclip, Trash2 } from 'lucide-react'
import { api } from '../api.js'
import { formatBytes } from '../lib/format.js'
import { Button, useToast } from './ui.jsx'

/** Danh sách tệp tải về được (tệp đề hoặc tệp bài nộp); onRemove có thì hiện nút xóa. */
export default function FileList({ files, onRemove, compact = false }) {
  const toast = useToast()
  const get = (f) => api.download(`/files/${f.id}`, f.original_name).catch((e) => toast({ message: e.message, tone: 'error' }))
  if (compact) {
    return (
      <span className="stack-sm" style={{ gap: 2 }}>
        {files.map((f) => (
          <button key={f.id} type="button" className="row-link" style={{ background: 'none', border: 0, padding: 0, cursor: 'pointer', textAlign: 'left', font: 'inherit' }} onClick={() => get(f)}>
            <Paperclip size={12} aria-hidden="true" /> {f.original_name}
          </button>
        ))}
      </span>
    )
  }
  return (
    <div className="stack-sm">
      {files.map((f) => (
        <div key={f.id} className="row row--between">
          <span className="file-chip">
            <Paperclip size={14} aria-hidden="true" />
            <span>{f.original_name}</span>
            <span className="tiny muted num">{formatBytes(f.size_bytes)}</span>
          </span>
          <span className="row" style={{ gap: 'var(--s-1)' }}>
            <Button variant="ghost" size="sm" icon={Download} onClick={() => get(f)}>Tải về</Button>
            {onRemove && <Button variant="ghost" size="sm" icon={Trash2} aria-label={`Xóa ${f.original_name}`} onClick={() => onRemove(f)} />}
          </span>
        </div>
      ))}
    </div>
  )
}
