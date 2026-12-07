import { ChevronLeft, ChevronRight } from 'lucide-react'
import { Link } from 'react-router-dom'
import { ICON } from './ui.jsx'

/** Chuyển sang câu trước / câu sau trong cùng assignment, không phải quay lại trang assignment. */
export default function ItemNav({ room, id }) {
  const items = room.group?.items || []
  const i = items.findIndex((x) => x.id === id)
  if (i < 0 || items.length < 2) return null
  const step = (x, dir) =>
    x ? (
      <Link className="btn btn--secondary btn--sm" to={`/bai/${x.id}`} title={x.title} rel={dir === 'prev' ? 'prev' : 'next'}>
        <span className="row" style={{ gap: 'var(--s-2)', flexWrap: 'nowrap' }}>
          {dir === 'prev' && <ChevronLeft size={ICON} aria-hidden="true" />}
          {dir === 'prev' ? 'Câu trước' : 'Câu sau'}
          {dir === 'next' && <ChevronRight size={ICON} aria-hidden="true" />}
        </span>
      </Link>
    ) : (
      <span />
    )
  return (
    <nav className="row row--between" aria-label="Chuyển câu" style={{ width: '100%' }}>
      {step(items[i - 1], 'prev')}
      <Link className="small muted" to={`/lop/${room.id}/assignment/${room.group.id}`}>
        Câu {i + 1}/{items.length} · {room.group.title}
      </Link>
      {step(items[i + 1], 'next')}
    </nav>
  )
}
