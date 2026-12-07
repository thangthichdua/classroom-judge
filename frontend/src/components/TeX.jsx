import katex from 'katex'
import 'katex/dist/katex.min.css'
import { useMemo } from 'react'

/** Công thức KaTeX; lỗi cú pháp hiện chữ đỏ tại chỗ thay vì làm vỡ trang (hữu ích khi xem trước lúc gõ). */
export default function TeX({ tex, block = false, label }) {
  const html = useMemo(
    () => katex.renderToString(tex || '', { throwOnError: false, displayMode: block, errorColor: 'var(--c-wa)' }),
    [tex, block],
  )
  return <span role="math" aria-label={label || tex} dangerouslySetInnerHTML={{ __html: html }} />
}

/**
 * Chữ xen công thức như đề của đồ án 1: "Tính $\int_0^1 x\,dx$". Không có dấu $ thì cả chuỗi là công thức
 * (mẫu đề cũ của đồ án 2).
 */
export function MathText({ text, block = false, plain = false }) {
  // plain: phương án trắc nghiệm, backend đã bọc công thức trong $...$ nên chuỗi không có $ là chữ thường
  if (!text?.includes('$')) return plain ? <span>{text}</span> : <TeX tex={text} block={block} />
  return (
    <span style={{ whiteSpace: 'pre-wrap' }}>
      {text.split('$').map((part, i) => (i % 2 ? <TeX key={i} tex={part} /> : part))}
    </span>
  )
}
