// Bảng tin lớp học kiểu Teams: bài đăng (có thể kèm tiêu đề thông báo), trả lời theo luồng, xóa bài.
import { Megaphone, MessageSquarePlus, Send, Trash2 } from 'lucide-react'
import { useEffect, useState } from 'react'
import { api } from '../api.js'
import { formatExact, relativeTime } from '../lib/format.js'
import { Button, EmptyState, ErrorState, Field, Input, SkeletonRows, Textarea, useAsync, useNow, useToast } from './ui.jsx'

const REFRESH_MS = 30_000
const initials = (name) => name.split(' ').filter(Boolean).slice(-2).map((w) => w[0]).join('').toUpperCase()

/** Ctrl/Cmd+Enter để gửi trong ô soạn. */
const submitOnCtrlEnter = (send) => (e) => {
  if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) {
    e.preventDefault()
    send()
  }
}

export default function ClassFeed({ room }) {
  const url = `/classrooms/${room.id}/posts`
  const q = useAsync(() => api.get(url), [url])
  const { setData } = q
  // Tải lại lặng lẽ (không hiện khung chờ) để thấy bài mới của người khác
  useEffect(() => {
    const t = setInterval(() => api.get(url).then(setData, () => {}), REFRESH_MS)
    return () => clearInterval(t)
  }, [url, setData])

  if (q.loading && !q.data) return <SkeletonRows n={3} />
  if (q.error) return <ErrorState error={q.error} onRetry={q.reload} />
  const archived = room.status === 'ARCHIVED'
  const addPost = (p) => setData((list) => [p, ...list])
  const addReply = (parentId, r) => setData((list) => list.map((p) => (p.id === parentId ? { ...p, replies: [...p.replies, r] } : p)))
  const remove = (id) => setData((list) => list.filter((p) => p.id !== id).map((p) => ({ ...p, replies: p.replies.filter((r) => r.id !== id) })))
  return (
    <div className="stack">
      {archived ? (
        <div className="notice">Lớp đã được lưu trữ: chỉ xem được bảng tin, không đăng bài mới.</div>
      ) : (
        <Composer url={url} onPosted={addPost} />
      )}
      {q.data.length === 0 ? (
        <EmptyState title="Bảng tin chưa có bài đăng nào" text="Đăng thông báo, câu hỏi hay tài liệu cho cả lớp ở đây." />
      ) : (
        q.data.map((p) => <Post key={p.id} post={p} url={url} archived={archived} onReply={addReply} onDeleted={remove} />)
      )}
    </div>
  )
}

function Composer({ url, onPosted }) {
  const toast = useToast()
  const [open, setOpen] = useState(false)
  const [title, setTitle] = useState('')
  const [content, setContent] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const close = () => {
    setOpen(false)
    setTitle('')
    setContent('')
    setError('')
  }
  const send = async () => {
    if (!content.trim()) return setError('Viết nội dung bài đăng')
    setBusy(true)
    try {
      onPosted(await api.post(url, { title: title.trim() || null, content }))
      toast({ message: 'Đã đăng bài lên bảng tin' })
      close()
    } catch (e) {
      setError(e.message)
    } finally {
      setBusy(false)
    }
  }
  if (!open) {
    return (
      <div>
        <Button icon={MessageSquarePlus} onClick={() => setOpen(true)}>
          Bài đăng mới
        </Button>
      </div>
    )
  }
  return (
    <form
      className="post post--composer stack-sm"
      onSubmit={(e) => {
        e.preventDefault()
        send()
      }}
    >
      <Field label="Tiêu đề" hint="Không bắt buộc. Có tiêu đề thì bài hiện là thông báo.">
        <Input maxLength={200} value={title} onChange={(e) => setTitle(e.target.value)} />
      </Field>
      <Field label="Nội dung" hint="Ctrl+Enter để đăng" error={error}>
        <Textarea
          autoFocus
          maxLength={5000}
          value={content}
          onChange={(e) => (setContent(e.target.value), setError(''))}
          onKeyDown={submitOnCtrlEnter(send)}
        />
      </Field>
      <div className="row" style={{ justifyContent: 'flex-end' }}>
        <Button variant="secondary" onClick={close}>
          Hủy
        </Button>
        <Button type="submit" icon={Send} loading={busy}>
          Đăng
        </Button>
      </div>
    </form>
  )
}

function Byline({ p, onDelete }) {
  const now = useNow()
  return (
    <div className="post__byline">
      <span className={`avatar${p.author_role === 'LECTURER' ? ' avatar--lecturer' : ''}`} aria-hidden="true">
        {initials(p.author_name)}
      </span>
      <strong>{p.author_name}</strong>
      {p.author_role === 'LECTURER' && <span className="badge badge--info">Giảng viên</span>}
      <time className="small muted num" dateTime={p.created_at} title={formatExact(p.created_at)}>
        {relativeTime(p.created_at, now)}
      </time>
      {p.can_delete && (
        <Button variant="ghost" size="sm" icon={Trash2} className="post__delete" aria-label="Xóa bài" onClick={onDelete} />
      )}
    </div>
  )
}

function Post({ post, url, archived, onReply, onDeleted }) {
  const toast = useToast()
  const del = async (p) => {
    const what = p.id === post.id && post.replies.length ? 'bài đăng này và các trả lời' : 'bài này'
    if (!window.confirm(`Xóa ${what}?`)) return
    try {
      await api.del(`${url}/${p.id}`)
      onDeleted(p.id)
    } catch (e) {
      toast({ message: e.message, tone: 'error' })
    }
  }
  return (
    <article className={`post${post.title ? ' post--notice' : ''}`} aria-label={post.title || `Bài đăng của ${post.author_name}`}>
      <Byline p={post} onDelete={() => del(post)} />
      {post.title && (
        <h3 className="post__title">
          <Megaphone size={18} aria-hidden="true" /> {post.title}
        </h3>
      )}
      <p className="post__content">{post.content}</p>
      {(post.replies.length > 0 || !archived) && (
        <div className="post__replies">
          {post.replies.map((r) => (
            <div key={r.id} className="post__reply">
              <Byline p={r} onDelete={() => del(r)} />
              <p className="post__content">{r.content}</p>
            </div>
          ))}
          {!archived && <ReplyBox url={url} parentId={post.id} onReply={(r) => onReply(post.id, r)} />}
        </div>
      )}
    </article>
  )
}

function ReplyBox({ url, parentId, onReply }) {
  const toast = useToast()
  const [text, setText] = useState('')
  const [busy, setBusy] = useState(false)
  const send = async () => {
    if (!text.trim() || busy) return
    setBusy(true)
    try {
      onReply(await api.post(url, { content: text, parent_id: parentId }))
      setText('')
    } catch (e) {
      toast({ message: e.message, tone: 'error' })
    } finally {
      setBusy(false)
    }
  }
  return (
    <div className="post__replybox">
      <Textarea
        className="textarea--reply"
        rows={1}
        maxLength={5000}
        placeholder="Trả lời"
        aria-label="Trả lời bài đăng"
        value={text}
        onChange={(e) => setText(e.target.value)}
        onKeyDown={submitOnCtrlEnter(send)}
      />
      <Button variant="ghost" icon={Send} aria-label="Gửi trả lời" loading={busy} disabled={!text.trim()} onClick={send} />
    </div>
  )
}
