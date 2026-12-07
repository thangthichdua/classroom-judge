import { BookOpen, ClipboardList, Clock, Code2, KeyRound, ListTodo, MapPin, Plus, Sigma } from 'lucide-react'
import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { api } from '../api.js'
import { useAuth } from '../auth.jsx'
import { blankWeekly, roomText, ScheduleEditor, weeklyToApi, weeklyValid } from '../components/Schedule.jsx'
import { MonthView, WeekView } from '../components/Timetable.jsx'
import {
  Button, Card, Deadline, Dialog, EmptyState, ErrorState, Field, ICON, Input, SkeletonCards,
  SkeletonRows, StatusBadge, Tabs, useAsync, useForm, useToast,
} from '../components/ui.jsx'
import { classColor, store, submissionStatus, TYPE_LABEL } from '../lib/format.js'
import { defaultMaxes, GRADE_ITEMS, parseScore } from '../lib/grades.js'
import { formatDate, isoDate, sessionsOn, slotTime } from '../lib/schedule.js'

/** Mã học phần và mã lớp (phòng đào tạo cấp) đặt cạnh nhau, ví dụ "MI3310 · Mã lớp 147235". */
export function ClassCodes({ room }) {
  return (
    <>
      <span className="mono">{room.course_code}</span> · Mã lớp <span className="mono num">{room.class_code}</span>
    </>
  )
}

export const TYPE_ICON = { CODING: Code2, ALGEBRA: Sigma, REGULAR: BookOpen }

export default function Home() {
  const { user } = useAuth()
  return user.role === 'LECTURER' ? <LecturerHome user={user} /> : <StudentHome user={user} />
}

/** Cả thẻ bấm được (liên kết phủ thẻ), nút bên trong vẫn bấm riêng được và không lồng trong <a>. */
function ClassCard({ room, children, slotRoom }) {
  const where = slotRoom || roomText(room) // thẻ của một buổi cụ thể thì ghi phòng của buổi đó
  return (
    <Card className="card--interactive" style={{ '--class-color': classColor(room.id) }}>
      <div className="card__stripe" />
      <div className="card__body stack-sm">
        <h3>
          <Link to={`/lop/${room.id}`} className="card__link">
            {room.name}
          </Link>
        </h3>
        <p className="small muted mono num">{`${room.course_code}-${room.class_code}-${room.semester}`}</p>
        <p className="small row" style={{ gap: 'var(--s-1)' }}>
          <MapPin size={14} aria-hidden="true" />
          {where ? <span className="mono">{where}</span> : <span className="muted">Chưa có phòng học</span>}
        </p>
        {children}
      </div>
    </Card>
  )
}

// ---------------------------------------------------------------- Sinh viên
const STUDENT_TABS = [
  { value: 'todo', label: 'Việc cần làm' },
  { value: 'timetable', label: 'Thời khóa biểu' },
  { value: 'today', label: 'Hôm nay' },
]

function StudentHome({ user }) {
  const [joining, setJoining] = useState(false)
  const [tab, setTabState] = useState(() => store.get('pref:studentHomeTab', 'todo'))
  const setTab = (v) => (setTabState(v), store.set('pref:studentHomeTab', v))
  const q = useAsync(async () => {
    const classes = await api.get('/classrooms')
    const lists = await Promise.all(classes.map((c) => api.get(`/classrooms/${c.id}/groups`)))
    const all = lists.flatMap((l, i) => l.map((g) => ({ ...g, room: classes[i] })))
    return { classes, all }
  }, [])
  const now = Date.now()
  // Assignment còn bài chưa nộp và chưa đóng
  const todo = (q.data?.all || [])
    .filter((g) => g.items.some((a) => a.business_status === 'NOT_TURNED_IN') && new Date(g.close_at) > now)
    .sort((a, b) => new Date(a.due_at) - new Date(b.due_at))

  return (
    <div className="page">
      <div className="page-head">
        <div className="page-head__title">
          <h1>Chào {user.full_name.split(' ').at(-1)}</h1>
          <p className="muted">Việc cần làm được xếp theo hạn nộp gần nhất.</p>
        </div>
        <Button icon={KeyRound} onClick={() => setJoining(true)}>
          Vào lớp bằng mã
        </Button>
      </div>
      <JoinDialog open={joining} onClose={() => setJoining(false)} onJoined={q.reload} />

      {q.loading ? (
        <div className="two-col">
          <SkeletonRows n={3} />
          <SkeletonCards n={2} />
        </div>
      ) : q.error ? (
        <ErrorState error={q.error} onRetry={q.reload} />
      ) : q.data.classes.length === 0 ? (
        <EmptyState
          title="Bạn chưa vào lớp nào"
          text="Giảng viên sẽ cho bạn một mã gồm 8 ký tự. Nhập mã đó để vào lớp và nhận bài tập."
          action={
            <Button icon={KeyRound} onClick={() => setJoining(true)}>
              Nhập mã lớp
            </Button>
          }
        />
      ) : (
        <div className="stack">
          <Tabs label="Trang chủ" value={tab} onChange={setTab} tabs={STUDENT_TABS} />
          <div role="tabpanel">
            {tab === 'timetable' && <TimetablePanel rooms={q.data.classes} />}
            {tab === 'today' && <TodayList rooms={q.data.classes} />}
            {tab === 'todo' && (
              <div className="two-col">
                <section aria-labelledby="todo-h">
                  <h2 className="section-title" id="todo-h">
                    <ListTodo size={ICON} aria-hidden="true" /> Việc cần làm ({todo.length})
                  </h2>
                  {todo.length === 0 ? (
                    <EmptyState title="Không còn bài nào cần làm" text="Assignment mới giảng viên giao sẽ hiện ở đây." />
                  ) : (
                    <div className="task-list">
                      {todo.map((g) => (
                        <GroupRow key={g.id} g={g} showClass />
                      ))}
                    </div>
                  )}
                </section>
                <section aria-labelledby="classes-h">
                  <h2 className="section-title" id="classes-h">
                    <BookOpen size={ICON} aria-hidden="true" /> Lớp của tôi
                  </h2>
                  <div className="stack">
                    {q.data.classes.map((room) => {
                      const n = todo.filter((g) => g.room.id === room.id).length
                      return (
                        <ClassCard key={room.id} room={room}>
                          <span className={`badge ${n ? 'badge--accent' : 'badge--done'}`}>
                            {n ? `${n} assignment cần làm` : 'Đã xong mọi bài'}
                          </span>
                        </ClassCard>
                      )
                    })}
                  </div>
                </section>
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  )
}

export function TaskRow({ a, showClass = false, lecturer = false }) {
  const Icon = TYPE_ICON[a.type]
  const status = submissionStatus(a.business_status, a.due_at)
  return (
    <Card as={Link} to={`/bai/${a.id}`} className="task card--interactive">
      <span className="task__icon" aria-hidden="true">
        <Icon size={ICON} />
      </span>
      <span className="stack-sm" style={{ gap: 2, minWidth: 0 }}>
        <span className="task__title">{a.title}</span>
        <span className="task__meta">
          <span>{TYPE_LABEL[a.type]}</span>
          {showClass && <span>{a.room.name}</span>}
          <span className="num">{Number(a.max_score)} điểm</span>
        </span>
      </span>
      <span className="task__side">
        {!lecturer && <StatusBadge status={status} />}
        <span className="small">
          <Deadline due={a.due_at} />
        </span>
      </span>
    </Card>
  )
}

/** Trạng thái của cả assignment với sinh viên: nộp đủ mọi bài mới là đã nộp. */
export function groupStatus(g) {
  const statuses = g.items.map((a) => a.business_status)
  if (statuses.includes('NOT_TURNED_IN')) return submissionStatus('NOT_TURNED_IN', g.due_at)
  if (statuses.every((s) => s === 'RETURNED')) return submissionStatus('RETURNED')
  return submissionStatus(statuses.includes('TURNED_IN_LATE') ? 'TURNED_IN_LATE' : 'TURNED_IN')
}

/** Một assignment (nhóm bài) trong danh sách: bấm vào để xem các bài bên trong. */
export function GroupRow({ g, showClass = false, lecturer = false }) {
  const done = g.items.filter((a) => a.business_status !== 'NOT_TURNED_IN').length
  const kinds = [...new Set(g.items.map((a) => TYPE_LABEL[a.type]))].join(', ')
  return (
    <Card as={Link} to={`/lop/${g.classroom_id}/assignment/${g.id}`} className="task card--interactive">
      <span className="task__icon" aria-hidden="true">
        <ClipboardList size={ICON} />
      </span>
      <span className="stack-sm" style={{ gap: 2, minWidth: 0 }}>
        <span className="task__title">{g.title}</span>
        <span className="task__meta">
          <span className="num">{g.items.length} bài</span>
          <span>{kinds}</span>
          {showClass && <span>{g.room.name}</span>}
          <span className="num">{Number(g.total_score)} điểm</span>
        </span>
      </span>
      <span className="task__side">
        {!lecturer && (
          <span className="row" style={{ gap: 'var(--s-2)' }}>
            <span className="small muted num">{done}/{g.items.length} bài</span>
            <StatusBadge status={groupStatus(g)} />
          </span>
        )}
        <span className="small">
          <Deadline due={g.due_at} />
        </span>
      </span>
    </Card>
  )
}

function JoinDialog({ open, onClose, onJoined }) {
  const toast = useToast()
  const navigate = useNavigate()
  const form = useForm({ join_code: '' }, {
    join_code: (v) => (v.trim().length === 8 ? '' : 'Mã lớp gồm đúng 8 ký tự'),
  })
  const [busy, setBusy] = useState(false)
  const submit = async () => {
    if (!form.validate()) return
    setBusy(true)
    try {
      const room = await api.post('/classrooms/join', { join_code: form.values.join_code.trim().toUpperCase() })
      toast({ message: `Đã vào lớp ${room.name}` })
      form.setValues({ join_code: '' })
      onClose()
      onJoined()
      navigate(`/lop/${room.id}`)
    } catch (e) {
      form.setServerErrors({ join_code: e.message })
    } finally {
      setBusy(false)
    }
  }
  return (
    <Dialog
      open={open}
      onClose={onClose}
      onSubmit={submit}
      title="Vào lớp bằng mã"
      footer={
        <>
          <Button variant="secondary" onClick={onClose}>
            Hủy
          </Button>
          <Button type="submit" loading={busy}>
            Vào lớp
          </Button>
        </>
      }
    >
      <Field label="Mã tham gia" hint="8 ký tự, giảng viên gửi cho lớp" error={form.errors.join_code}>
        <Input className="input--mono" maxLength={8} autoComplete="off" {...form.bind('join_code')} />
      </Field>
    </Dialog>
  )
}

// ---------------------------------------------------------------- Giảng viên
function LecturerHome() {
  const [creating, setCreating] = useState(false)
  const q = useAsync(() => api.get('/classrooms'), [])
  return (
    <div className="page">
      <div className="page-head">
        <div className="page-head__title">
          <h1>Lớp của tôi</h1>
          <p className="muted">Mở lớp để xem mã tham gia gửi cho sinh viên.</p>
        </div>
        <Button icon={Plus} onClick={() => setCreating(true)}>
          Tạo lớp
        </Button>
      </div>
      <CreateClassDialog open={creating} onClose={() => setCreating(false)} onCreated={q.reload} />
      {q.loading ? (
        <SkeletonCards n={3} />
      ) : q.error ? (
        <ErrorState error={q.error} onRetry={q.reload} />
      ) : q.data.length === 0 ? (
        <EmptyState
          title="Bạn chưa có lớp nào"
          text="Tạo lớp đầu tiên, hệ thống sẽ sinh mã tham gia để gửi cho sinh viên."
          action={
            <Button icon={Plus} onClick={() => setCreating(true)}>
              Tạo lớp
            </Button>
          }
        />
      ) : (
        <LecturerTabs rooms={q.data} />
      )}
    </div>
  )
}

const HOME_TABS = [
  { value: 'list', label: 'Danh sách' },
  { value: 'timetable', label: 'Thời khóa biểu' },
  { value: 'today', label: 'Hôm nay' },
]

function LecturerTabs({ rooms }) {
  const [tab, setTabState] = useState(() => store.get('pref:homeTab', 'list'))
  const setTab = (v) => (setTabState(v), store.set('pref:homeTab', v))
  return (
    <div className="stack">
      <Tabs label="Cách xem lớp" value={tab} onChange={setTab} tabs={HOME_TABS} />
      <div role="tabpanel">
        {tab === 'list' && <CourseGroups rooms={rooms} />}
        {tab === 'timetable' && <TimetablePanel rooms={rooms} />}
        {tab === 'today' && <TodayList rooms={rooms} />}
      </div>
    </div>
  )
}

/** Thời khóa biểu theo tuần / tháng, dùng chung cho trang chủ giảng viên và sinh viên. */
function TimetablePanel({ rooms }) {
  const [view, setViewState] = useState(() => store.get('pref:ttView', 'week'))
  const setView = (v) => (setViewState(v), store.set('pref:ttView', v))
  return (
    <div className="stack">
      <div className="segmented" role="group" aria-label="Xem thời khóa biểu theo">
        {[['week', 'Tuần'], ['month', 'Tháng']].map(([v, label]) => (
          <button key={v} type="button" className="segmented__btn" aria-pressed={view === v} onClick={() => setView(v)}>
            {label}
          </button>
        ))}
      </div>
      {view === 'week' ? <WeekView rooms={rooms} /> : <MonthView rooms={rooms} />}
    </div>
  )
}

function CourseGroups({ rooms: all }) {
  return (
    <div className="stack-lg">
      {byCourse(all).map(([code, { name, rooms }]) => (
        <section key={code} className="stack" aria-labelledby={`course-${code}`}>
          <h2 className="course-head" id={`course-${code}`}>
            <span className="course-head__icon"><BookOpen size={20} aria-hidden="true" /></span>
            <span className="course-head__name">{name}</span>
            <span className="course-head__code mono">{code}</span>
            <span className="course-head__count num">{rooms.length} lớp</span>
          </h2>
          <div className="grid-cards">
            {rooms.map((room) => (
              <ClassCard key={room.id} room={room}>
                {room.status === 'ARCHIVED' && <span className="badge badge--none">Đã lưu trữ</span>}
              </ClassCard>
            ))}
          </div>
        </section>
      ))}
    </div>
  )
}

/** Mọi buổi học hôm nay (kể cả học bù, buổi đã nghỉ), xếp theo giờ, không chia theo học phần. */
function TodayList({ rooms }) {
  const today = sessionsOn(rooms, isoDate(new Date()))
  if (today.length === 0) {
    return <EmptyState title="Hôm nay không có buổi học nào" text="Lịch học cố định và buổi học bù của các lớp sẽ hiện ở đây đúng ngày." />
  }
  return (
    <div className="grid-cards">
      {today.map((x) => (
        <ClassCard key={`${x.room.id}-${x.kind}-${x.slot.id}`} room={x.room} slotRoom={x.slot.room}>
          <p className="small num row" style={{ gap: 'var(--s-1)' }}>
            <Clock size={14} aria-hidden="true" /> {slotTime(x.slot)}
          </p>
          {x.kind === 'makeup' && <span className="badge badge--info">Học bù</span>}
          {x.kind === 'cancelled' && (
            <span className="badge badge--overdue">Nghỉ, học bù ngày {formatDate(x.makeup.session_date)}</span>
          )}
        </ClassCard>
      ))}
    </div>
  )
}

/** Nhóm lớp theo học phần (mã học phần), xếp theo mã; lớp đang hoạt động trước lớp đã lưu trữ. */
export function byCourse(rooms) {
  const groups = new Map()
  for (const r of rooms) {
    if (!groups.has(r.course_code)) groups.set(r.course_code, { name: r.course_name || r.course_code, rooms: [] })
    groups.get(r.course_code).rooms.push(r)
  }
  for (const g of groups.values()) g.rooms.sort((x, y) => (x.status === 'ARCHIVED') - (y.status === 'ARCHIVED'))
  return [...groups.entries()].sort(([a], [b]) => a.localeCompare(b))
}

function CreateClassDialog({ open, onClose, onCreated }) {
  const toast = useToast()
  const blank = { course_code: '', class_code: '', course_name: '', credits: '3', name: '', semester: '20261' }
  const form = useForm(blank, {
    course_code: (v) => (v.trim() ? (v.trim().length <= 10 ? '' : 'Tối đa 10 ký tự') : 'Vui lòng nhập mã học phần'),
    class_code: (v) => (/^\d{6}$/.test(v.trim()) ? '' : 'Mã lớp gồm 6 chữ số, ví dụ 147235'),
    course_name: (v) => (v.trim() ? '' : 'Vui lòng nhập tên học phần'),
    credits: (v) => (/^\d+$/.test(v) && +v >= 1 && +v <= 20 ? '' : 'Số tín chỉ từ 1 đến 20'),
    name: (v) => (v.trim() ? '' : 'Vui lòng đặt tên lớp'),
    semester: (v) => (/^\d{5}$/.test(v) ? '' : 'Học kỳ gồm 5 chữ số, ví dụ 20261'),
  })
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [slots, setSlots] = useState(() => [blankWeekly()])
  const [maxes, setMaxes] = useState(defaultMaxes)
  const maxError = GRADE_ITEMS.find((i) => !(+parseScore(maxes[`max_${i.k}`]) > 0))
  const [slotErrors, setSlotErrors] = useState(false)
  const submit = async () => {
    setError('')
    setSlotErrors(true)
    if (!form.validate() || !weeklyValid(slots) || maxError) return
    setBusy(true)
    const v = form.values
    try {
      const room = await api.post('/classrooms', {
        course_code: v.course_code.trim().toUpperCase(), class_code: v.class_code.trim(),
        course_name: v.course_name.trim(), credits: +v.credits,
        name: v.name.trim(), semester: v.semester, schedules: weeklyToApi(slots),
        grade_max: Object.fromEntries(Object.entries(maxes).map(([k, x]) => [k, parseScore(x)])),
      })
      toast({ message: `Đã tạo lớp ${room.name}. Mở lớp để xem mã tham gia.` })
      form.setValues(blank)
      setSlots([blankWeekly()])
      setMaxes(defaultMaxes())
      setSlotErrors(false)
      onClose()
      onCreated()
    } catch (e) {
      if (e.status === 409 && e.message.startsWith('Mã lớp')) form.setServerErrors({ class_code: e.message })
      else {
        form.setServerErrors(e.fields || {})
        setError(e.message)
      }
    } finally {
      setBusy(false)
    }
  }
  return (
    <Dialog
      open={open}
      onClose={onClose}
      onSubmit={submit}
      title="Tạo lớp học"
      footer={
        <>
          <Button variant="secondary" onClick={onClose}>
            Hủy
          </Button>
          <Button type="submit" loading={busy}>
            Tạo lớp
          </Button>
        </>
      }
    >
      {error && (
        <div className="notice notice--error" role="alert">
          {error}
        </div>
      )}
      <Field label="Tên lớp" error={form.errors.name}>
        <Input placeholder="Lập trình C - nhóm 1" {...form.bind('name')} />
      </Field>
      <div className="form-grid">
        <Field label="Mã học phần" error={form.errors.course_code}>
          <Input className="input--mono" placeholder="MI3310" {...form.bind('course_code')} />
        </Field>
        <Field label="Mã lớp" hint="Do phòng đào tạo cấp, khác mã tham gia" error={form.errors.class_code}>
          <Input className="input--mono" inputMode="numeric" maxLength={6} placeholder="147235" {...form.bind('class_code')} />
        </Field>
      </div>
      <div className="form-grid">
        <Field label="Tên học phần" error={form.errors.course_name}>
          <Input placeholder="Kỹ thuật lập trình" {...form.bind('course_name')} />
        </Field>
        <Field label="Số tín chỉ" error={form.errors.credits}>
          <Input type="number" min={1} max={20} {...form.bind('credits')} />
        </Field>
      </div>
      <Field label="Học kỳ" hint="Năm bắt đầu + số kỳ, ví dụ 20261" error={form.errors.semester}>
        <Input inputMode="numeric" {...form.bind('semester')} />
      </Field>
      <ScheduleEditor slots={slots} onChange={setSlots} showErrors={slotErrors} />
      <fieldset className="fieldset">
        <legend>Điểm tối đa từng mục</legend>
        <div className="form-grid form-grid--max">
          {GRADE_ITEMS.map((i) => (
            <Field key={i.k} label={i.label}>
              <Input
                inputMode="decimal"
                className="num"
                value={maxes[`max_${i.k}`]}
                onChange={(e) => setMaxes((m) => ({ ...m, [`max_${i.k}`]: e.target.value }))}
              />
            </Field>
          ))}
        </div>
        {slotErrors && maxError && (
          <span className="field__error" role="alert">Điểm tối đa của mục {maxError.label.toLowerCase()} phải là số lớn hơn 0</span>
        )}
        <span className="field__hint">Sửa được sau ở trang Thống kê điểm, cùng với công thức tính điểm quá trình và học phần.</span>
      </fieldset>
    </Dialog>
  )
}
