// Thời khóa biểu của giảng viên: xem theo tuần (lưới giờ) hoặc theo tháng (chấm màu + chi tiết ngày).
import { CalendarDays, ChevronLeft, ChevronRight, MapPin } from 'lucide-react'
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { classColor } from '../lib/format.js'
import {
  addDays, dayMarks, formatDate, isoDate, minutes, mondayOf, parseIso, sessionsOn, slotTime, WEEKDAY_SHORT, WEEKDAYS,
  weekdayOf,
} from '../lib/schedule.js'
import { Button } from './ui.jsx'

const PX_PER_MIN = 0.8
const MONTHS = 'Tháng 1,Tháng 2,Tháng 3,Tháng 4,Tháng 5,Tháng 6,Tháng 7,Tháng 8,Tháng 9,Tháng 10,Tháng 11,Tháng 12'.split(',')

/** Số tuần theo ISO 8601 (tuần bắt đầu thứ hai). */
export function isoWeek(d) {
  const thursday = addDays(mondayOf(d), 3)
  const jan1 = new Date(thursday.getFullYear(), 0, 1)
  return { week: Math.floor((thursday - jan1) / 864e5 / 7) + 1, year: thursday.getFullYear() }
}

/** Nhãn ngắn của buổi: "Học bù", "Nghỉ, bù ngày 28/11/2026" hoặc rỗng. */
function kindNote(x) {
  if (x.kind === 'makeup') return x.makeup.replaces_date ? `Học bù cho buổi ${formatDate(x.makeup.replaces_date)}` : 'Học bù'
  if (x.kind === 'cancelled') return `Nghỉ, học bù ngày ${formatDate(x.makeup.session_date)}`
  return ''
}

const title = (room) => `${room.class_code} - ${room.course_name || room.name}`

function Pager({ label, onPrev, onNext, onToday }) {
  return (
    <div className="row tt-pager">
      <Button variant="ghost" icon={ChevronLeft} aria-label="Trước" onClick={onPrev} />
      <strong className="tt-pager__label num" aria-live="polite">{label}</strong>
      <Button variant="ghost" icon={ChevronRight} aria-label="Sau" onClick={onNext} />
      <Button variant="secondary" size="sm" onClick={onToday}>
        Hôm nay
      </Button>
    </div>
  )
}

export function Legend() {
  return (
    <div className="legend">
      <span><span className="tt-dot tt-dot--regular" /> Lịch học cố định</span>
      <span><span className="tt-dot tt-dot--changed" /> Có buổi thay đổi</span>
      <span><span className="tt-dot tt-dot--makeup" /> Học bù</span>
    </div>
  )
}

/** Lưới tuần: mỗi cột một ngày, mỗi buổi một khối đặt theo giờ. */
export function WeekView({ rooms }) {
  const [monday, setMonday] = useState(() => mondayOf(new Date()))
  const days = [0, 1, 2, 3, 4, 5, 6].map((i) => addDays(monday, i))
  const perDay = days.map((d) => sessionsOn(rooms, isoDate(d)))
  const laneInfo = perDay.map(lanesOf)
  const all = perDay.flat()
  const from = Math.min(6 * 60, ...all.map((x) => Math.floor(minutes(x.slot.start_time) / 60) * 60))
  const to = Math.max(20 * 60, ...all.map((x) => Math.ceil(minutes(x.slot.end_time) / 60) * 60))
  const hours = Array.from({ length: (to - from) / 60 + 1 }, (_, i) => from / 60 + i)
  const { week, year } = isoWeek(monday)
  const today = isoDate(new Date())
  return (
    <div className="stack">
      <Pager
        label={`Tuần ${week} - ${year}`}
        onPrev={() => setMonday(addDays(monday, -7))}
        onNext={() => setMonday(addDays(monday, 7))}
        onToday={() => setMonday(mondayOf(new Date()))}
      />
      <div className="tt-scroll">
        <div className="tt-week" style={{ '--tt-h': `${(to - from) * PX_PER_MIN}px` }}>
          <div className="tt-week__corner" />
          {days.map((d) => (
            <div key={isoDate(d)} className="tt-week__head" aria-current={isoDate(d) === today ? 'date' : undefined}>
              <span className="small">{WEEKDAYS[weekdayOf(d)]}</span>
              <strong className="num">{formatDate(isoDate(d))}</strong>
            </div>
          ))}
          <div className="tt-week__hours">
            {hours.map((h) => (
              <span key={h} className="num small muted" style={{ top: (h * 60 - from) * PX_PER_MIN }}>
                {String(h).padStart(2, '0')}:00
              </span>
            ))}
          </div>
          {days.map((d, i) => (
            <div key={isoDate(d)} className="tt-week__day">
              {hours.map((h) => (
                <span key={h} className="tt-week__line" style={{ top: (h * 60 - from) * PX_PER_MIN }} />
              ))}
              {perDay[i].map((x) => (
                <SessionBlock key={`${x.room.id}-${x.kind}-${x.slot.id}`} x={x} from={from} lanes={laneInfo[i]} />
              ))}
            </div>
          ))}
        </div>
      </div>
    </div>
  )
}

/** Xếp các buổi chồng giờ trong một ngày sang làn khác nhau: trả Map buổi -> [làn, số làn]. */
function lanesOf(list) {
  const lanes = new Map()
  const ends = []
  for (const x of list) {
    const start = minutes(x.slot.start_time)
    let lane = ends.findIndex((e) => e <= start)
    if (lane === -1) lane = ends.length
    ends[lane] = minutes(x.slot.end_time)
    lanes.set(x, lane)
  }
  return { lanes, count: Math.max(1, ends.length) }
}

function SessionBlock({ x, from, lanes }) {
  const start = minutes(x.slot.start_time)
  const lane = lanes.lanes.get(x)
  const note = kindNote(x)
  return (
    <Link
      to={`/lop/${x.room.id}`}
      className={`tt-block tt-block--${x.kind}`}
      style={{
        '--class-color': classColor(x.room.id),
        top: (start - from) * PX_PER_MIN,
        height: (minutes(x.slot.end_time) - start) * PX_PER_MIN,
        left: `calc(${(lane / lanes.count) * 100}% + 2px)`,
        width: `calc(${100 / lanes.count}% - 4px)`,
      }}
    >
      <strong className="tt-block__title">{title(x.room)}</strong>
      <span className="tt-block__meta">
        <CalendarDays size={12} aria-hidden="true" /> <span className="num">{slotTime(x.slot)}</span>
      </span>
      <span className="tt-block__meta">
        <MapPin size={12} aria-hidden="true" /> <span className="mono">{x.slot.room}</span>
      </span>
      {note && <span className="tt-block__note">{note}</span>}
    </Link>
  )
}

/** Lịch tháng: chấm cam/đỏ/xanh dưới ngày, bấm ngày để xem các buổi ở khung bên phải. */
export function MonthView({ rooms }) {
  const [month, setMonth] = useState(() => new Date(new Date().getFullYear(), new Date().getMonth(), 1))
  const [picked, setPicked] = useState(() => isoDate(new Date()))
  const today = isoDate(new Date())
  const start = mondayOf(month)
  const weeks = Math.ceil((weekdayOf(month) - 2 + new Date(month.getFullYear(), month.getMonth() + 1, 0).getDate()) / 7)
  const cells = Array.from({ length: weeks * 7 }, (_, i) => addDays(start, i))
  const shift = (n) => setMonth(new Date(month.getFullYear(), month.getMonth() + n, 1))
  const sessions = sessionsOn(rooms, picked)
  const pickedDate = parseIso(picked)
  return (
    <div className="tt-month">
      <div className="stack">
        <Pager
          label={`${MONTHS[month.getMonth()]}, ${month.getFullYear()}`}
          onPrev={() => shift(-1)}
          onNext={() => shift(1)}
          onToday={() => {
            setMonth(new Date(new Date().getFullYear(), new Date().getMonth(), 1))
            setPicked(today)
          }}
        />
        <div className="tt-cal" role="grid" aria-label="Lịch tháng">
          {Object.values(WEEKDAY_SHORT).map((w) => (
            <span key={w} className="tt-cal__wd" role="columnheader">{w}</span>
          ))}
          {cells.map((d) => {
            const iso = isoDate(d)
            const m = dayMarks(rooms, iso)
            const marks = [m.regular && 'regular', m.changed && 'changed', m.makeup && 'makeup'].filter(Boolean)
            return (
              <button
                key={iso}
                type="button"
                role="gridcell"
                className="tt-cal__day"
                data-out={d.getMonth() !== month.getMonth() || undefined}
                aria-current={iso === today ? 'date' : undefined}
                aria-selected={iso === picked}
                aria-label={`${WEEKDAYS[weekdayOf(d)]} ${formatDate(iso)}${marks.length ? ', có lịch học' : ''}`}
                onClick={() => setPicked(iso)}
              >
                <span className="tt-cal__num num">{d.getDate()}</span>
                <span className="tt-cal__dots" aria-hidden="true">
                  {marks.map((k) => <span key={k} className={`tt-dot tt-dot--${k}`} />)}
                </span>
              </button>
            )
          })}
        </div>
        <Legend />
      </div>
      <section className="tt-detail" aria-live="polite">
        <h3>{WEEKDAYS[weekdayOf(pickedDate)]}, {formatDate(picked)}</h3>
        {sessions.length === 0 ? (
          <p className="muted">Không có buổi học nào.</p>
        ) : (
          sessions.map((x) => <SessionDetail key={`${x.room.id}-${x.kind}-${x.slot.id}`} x={x} />)
        )}
      </section>
    </div>
  )
}

export function SessionDetail({ x }) {
  const note = kindNote(x)
  return (
    <div className={`tt-item tt-item--${x.kind}`}>
      <span className="tt-item__time num">
        {x.slot.start_time.slice(0, 5)}
        <span aria-hidden="true" className="tt-item__bar" />
        {x.slot.end_time.slice(0, 5)}
      </span>
      <div className="stack-sm" style={{ gap: 2, minWidth: 0 }}>
        <Link to={`/lop/${x.room.id}`} className="tt-item__title">
          {title(x.room)} - {x.room.course_code}
        </Link>
        <dl className="tt-item__dl">
          <dt>Thời gian</dt>
          <dd className="num">{slotTime(x.slot)}</dd>
          <dt>Địa điểm</dt>
          <dd className="mono">{x.slot.room}</dd>
          <dt>Lớp</dt>
          <dd>{x.room.name}</dd>
        </dl>
        {note && <span className={`badge ${x.kind === 'makeup' ? 'badge--info' : 'badge--overdue'}`}>{note}</span>}
      </div>
    </div>
  )
}
