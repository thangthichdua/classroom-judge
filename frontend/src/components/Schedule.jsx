// Nhập lịch học (theo tiết hoặc theo giờ), sửa lịch cố định, thêm/xóa buổi học bù, thẻ lịch học trong trang lớp.
import { CalendarClock, CalendarPlus, MapPin, Pencil, Plus, Trash2 } from 'lucide-react'
import { useState } from 'react'
import { api } from '../api.js'
import {
  addDays, blankSlot, formatDate, isoDate, PERIODS, parseIso, regularDates, roomsOf, slotError, slotTime, slotToApi,
  slotToForm, WEEKDAYS, weekdayOf,
} from '../lib/schedule.js'
import { Button, Card, DateTimeInput, Dialog, Field, ICON, Input, Select, useToast } from './ui.jsx'

const periodOptions = (half, i) =>
  [1, 2, 3, 4, 5, 6].map((p) => (
    <option key={p} value={p}>
      {p} ({PERIODS[p + (half === 'C' ? 6 : 0)][i]})
    </option>
  ))

/** Một buổi học: ô chọn ngày (children) + theo tiết hoặc theo giờ + phòng. */
export function SlotFields({ value, onChange, error, children }) {
  const set = (k) => (e) => onChange({ ...value, [k]: e.target.value })
  return (
    <div className="slot stack-sm">
      <div className="form-grid">
        {children}
        <Field label="Chọn giờ học">
          <Select value={value.mode} onChange={set('mode')}>
            <option value="period">Theo tiết</option>
            <option value="time">Theo giờ bắt đầu/kết thúc</option>
          </Select>
        </Field>
      </div>
      {value.mode === 'period' ? (
        <div className="form-grid form-grid--3">
          <Field label="Buổi">
            <Select value={value.half} onChange={set('half')}>
              <option value="S">Sáng</option>
              <option value="C">Chiều</option>
            </Select>
          </Field>
          <Field label="Từ tiết">
            <Select value={value.from} onChange={set('from')}>{periodOptions(value.half, 0)}</Select>
          </Field>
          <Field label="Đến tiết">
            <Select value={value.to} onChange={set('to')}>{periodOptions(value.half, 1)}</Select>
          </Field>
        </div>
      ) : (
        <div className="form-grid form-grid--3">
          <Field label="Giờ bắt đầu">
            <Input type="time" className="num" value={value.start} onChange={set('start')} />
          </Field>
          <Field label="Giờ kết thúc">
            <Input type="time" className="num" value={value.end} onChange={set('end')} />
          </Field>
        </div>
      )}
      <Field label="Phòng học" hint="Tòa-phòng, ví dụ D5-106" error={error}>
        <Input className="input--mono" placeholder="D5-106" maxLength={9} autoComplete="off" value={value.room} onChange={set('room')} />
      </Field>
    </div>
  )
}

export const blankWeekly = () => blankSlot({ weekday: '2' })
export const weeklyToApi = (slots) => slots.map((s) => ({ weekday: +s.weekday, ...slotToApi(s) }))
export const weeklyValid = (slots) => slots.every((s) => !slotError(s))

/** Danh sách buổi học cố định trong tuần (thêm/bớt buổi). */
export function ScheduleEditor({ slots, onChange, showErrors }) {
  const update = (i, v) => onChange(slots.map((s, j) => (j === i ? v : s)))
  return (
    <fieldset className="fieldset">
      <legend>Lịch học hằng tuần</legend>
      {slots.map((s, i) => (
        <div key={i} className="slot-box stack-sm">
          {slots.length > 1 && (
            <div className="row row--between">
              <span className="small muted">Buổi {i + 1}</span>
              <Button variant="ghost" size="sm" icon={Trash2} onClick={() => onChange(slots.filter((_, j) => j !== i))}>
                Bỏ buổi này
              </Button>
            </div>
          )}
          <SlotFields value={s} onChange={(v) => update(i, v)} error={showErrors ? slotError(s) : ''}>
            <Field label="Ngày trong tuần">
              <Select value={s.weekday} onChange={(e) => update(i, { ...s, weekday: e.target.value })}>
                {Object.entries(WEEKDAYS).map(([k, label]) => (
                  <option key={k} value={k}>
                    {label}
                  </option>
                ))}
              </Select>
            </Field>
          </SlotFields>
        </div>
      ))}
      <div>
        <Button variant="secondary" size="sm" icon={Plus} onClick={() => onChange([...slots, { ...slots.at(-1), weekday: '4' }])}>
          Thêm buổi trong tuần
        </Button>
      </div>
    </fieldset>
  )
}

function useSave(onSaved, onClose) {
  const toast = useToast()
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const run = async (call, message) => {
    setError('')
    setBusy(true)
    try {
      onSaved(await call())
      toast({ message })
      onClose()
    } catch (e) {
      setError(e.message)
    } finally {
      setBusy(false)
    }
  }
  return { busy, error, run }
}

const footer = (onClose, busy, label) => (
  <>
    <Button variant="secondary" onClick={onClose}>
      Hủy
    </Button>
    <Button type="submit" loading={busy}>
      {label}
    </Button>
  </>
)

/** Sửa lịch học cố định của lớp (giảng viên). Gắn key theo lớp để mở lại là lấy lịch mới nhất. */
export function ScheduleDialog({ room, open, onClose, onSaved }) {
  const [slots, setSlots] = useState(() => (room.schedules.length ? room.schedules.map((s) => slotToForm(s, { weekday: String(s.weekday) })) : [blankWeekly()]))
  const [showErrors, setShowErrors] = useState(false)
  const save = useSave(onSaved, onClose)
  const submit = () => {
    setShowErrors(true)
    if (!weeklyValid(slots)) return
    save.run(() => api.put(`/classrooms/${room.id}/schedules`, { schedules: weeklyToApi(slots) }), 'Đã lưu lịch học')
  }
  return (
    <Dialog open={open} onClose={onClose} onSubmit={submit} title="Lịch học của lớp" footer={footer(onClose, save.busy, 'Lưu lịch học')}>
      {save.error && <div className="notice notice--error" role="alert">{save.error}</div>}
      <ScheduleEditor slots={slots} onChange={setSlots} showErrors={showErrors} />
    </Dialog>
  )
}

/** Thêm buổi học bù vào một ngày bất kỳ, có thể ghi là bù cho buổi cố định nào. */
export function MakeupDialog({ room, open, onClose, onSaved }) {
  const first = room.schedules[0]
  const [slot, setSlot] = useState(() => (first ? slotToForm(first) : blankSlot()))
  const [date, setDate] = useState(() => isoDate(addDays(new Date(), 1)))
  const [replaces, setReplaces] = useState('')
  const [showErrors, setShowErrors] = useState(false)
  const save = useSave(onSaved, onClose)
  const dateError = date ? '' : 'Nhập ngày dạng dd/mm/yyyy'
  const submit = () => {
    setShowErrors(true)
    if (dateError || slotError(slot)) return
    const body = { session_date: date, replaces_date: replaces || null, ...slotToApi(slot) }
    save.run(() => api.post(`/classrooms/${room.id}/makeups`, body), 'Đã thêm buổi học bù')
  }
  return (
    <Dialog open={open} onClose={onClose} onSubmit={submit} title="Thêm buổi học bù" footer={footer(onClose, save.busy, 'Thêm buổi học bù')}>
      {save.error && <div className="notice notice--error" role="alert">{save.error}</div>}
      <SlotFields value={slot} onChange={setSlot} error={showErrors ? slotError(slot) : ''}>
        <Field label="Ngày học bù" error={showErrors ? dateError : ''}>
          <DateTimeInput dateOnly value={date} onChange={(e) => setDate(e.target.value)} />
        </Field>
      </SlotFields>
      <Field label="Bù cho buổi" hint="Buổi cố định được nghỉ sẽ hiện là đã thay đổi trên thời khóa biểu">
        <Select value={replaces} onChange={(e) => setReplaces(e.target.value)}>
          <option value="">Không, đây là buổi học thêm</option>
          {regularDates(room).map((d) => (
            <option key={d} value={d}>
              {WEEKDAYS[weekdayOf(parseIso(d))]} {formatDate(d)}
            </option>
          ))}
        </Select>
      </Field>
    </Dialog>
  )
}

/** Một dòng "Thứ hai · Chiều, tiết 1 - 3 (12:30 - 14:55) · D9-205". */
export function SlotLine({ day, slot, children }) {
  return (
    <li className="slot-line">
      <span className="slot-line__day">{day}</span>
      <span className="num">{slotTime(slot)}</span>
      <span className="row" style={{ gap: 'var(--s-1)' }}>
        <MapPin size={14} aria-hidden="true" />
        <span className="mono">{slot.room}</span>
      </span>
      {children}
    </li>
  )
}

/** Thẻ "Lịch học" trong trang lớp: lịch cố định + buổi học bù sắp tới; giảng viên sửa/thêm/xóa được. */
export function ScheduleCard({ room, setRoom, lecturer = false }) {
  const [dialog, setDialog] = useState(null) // 'schedule' | 'makeup'
  const toast = useToast()
  const today = isoDate(new Date())
  const upcoming = room.makeups.filter((m) => m.session_date >= today)
  const remove = async (m) => {
    try {
      setRoom(await api.del(`/classrooms/${room.id}/makeups/${m.id}`))
      toast({ message: `Đã xóa buổi học bù ngày ${formatDate(m.session_date)}` })
    } catch (e) {
      toast({ message: e.message, tone: 'error' })
    }
  }
  return (
    <Card style={{ marginBottom: 'var(--s-6)' }}>
      <div className="card__body stack">
        <div className="row row--between">
          <h2 className="section-title" style={{ margin: 0 }}>
            <CalendarClock size={ICON} aria-hidden="true" /> Lịch học
          </h2>
          {lecturer && (
            <div className="row">
              <Button variant="ghost" size="sm" icon={Pencil} onClick={() => setDialog('schedule')}>
                Sửa lịch học
              </Button>
              <Button variant="secondary" size="sm" icon={CalendarPlus} onClick={() => setDialog('makeup')}>
                Thêm buổi học bù
              </Button>
            </div>
          )}
        </div>
        {room.schedules.length === 0 ? (
          <p className="muted">Lớp chưa có lịch học và phòng học{lecturer && ', bấm "Sửa lịch học" để thêm'}.</p>
        ) : (
          <ul className="slot-list">
            {room.schedules.map((s) => (
              <SlotLine key={s.id ?? `${s.weekday}${s.start_time}`} day={WEEKDAYS[s.weekday]} slot={s} />
            ))}
          </ul>
        )}
        {upcoming.length > 0 && (
          <div className="stack-sm">
            <h3 className="small muted">Học bù sắp tới</h3>
            <ul className="slot-list">
              {upcoming.map((m) => (
                <SlotLine key={m.id} day={`${WEEKDAYS[weekdayOf(parseIso(m.session_date))]} ${formatDate(m.session_date)}`} slot={m}>
                  {m.replaces_date && <span className="badge badge--info">Bù buổi {formatDate(m.replaces_date)}</span>}
                  {lecturer && (
                    <Button variant="ghost" size="sm" icon={Trash2} aria-label={`Xóa buổi học bù ngày ${formatDate(m.session_date)}`} onClick={() => remove(m)} />
                  )}
                </SlotLine>
              ))}
            </ul>
          </div>
        )}
      </div>
      {lecturer && dialog === 'schedule' && <ScheduleDialog room={room} open onClose={() => setDialog(null)} onSaved={setRoom} />}
      {lecturer && dialog === 'makeup' && <MakeupDialog room={room} open onClose={() => setDialog(null)} onSaved={setRoom} />}
    </Card>
  )
}

/** "D9-205" hoặc "D9-205, D7-202"; lớp chưa có lịch thì null. */
export const roomText = (room) => roomsOf(room).join(', ') || null
