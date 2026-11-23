// Lịch học: giờ các tiết, nhãn buổi học, và buổi nào rơi vào ngày nào (lịch cố định + học bù).

/** Giờ tiết 1-12 (1-6 sáng, 7-12 chiều), giống PERIODS ở backend. */
export const PERIODS = {
  1: ['06:45', '07:30'], 2: ['07:30', '08:15'], 3: ['08:25', '09:10'], 4: ['09:20', '10:05'],
  5: ['10:15', '11:00'], 6: ['11:00', '11:45'], 7: ['12:30', '13:15'], 8: ['13:15', '14:00'],
  9: ['14:10', '14:55'], 10: ['15:05', '15:50'], 11: ['16:00', '16:45'], 12: ['16:45', '17:30'],
}

/** 2 = thứ hai ... 8 = chủ nhật (cách đánh số của trường và của API). */
export const WEEKDAYS = { 2: 'Thứ hai', 3: 'Thứ ba', 4: 'Thứ tư', 5: 'Thứ năm', 6: 'Thứ sáu', 7: 'Thứ bảy', 8: 'Chủ nhật' }
export const WEEKDAY_SHORT = { 2: 'T2', 3: 'T3', 4: 'T4', 5: 'T5', 6: 'T6', 7: 'T7', 8: 'CN' }

const pad = (n) => String(n).padStart(2, '0')
export const hhmm = (t) => t.slice(0, 5)
export const minutes = (t) => +t.slice(0, 2) * 60 + +t.slice(3, 5)
export const isoDate = (d) => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`
export const formatDate = (iso) => iso.split('-').reverse().join('/')
export const weekdayOf = (d) => (d.getDay() === 0 ? 8 : d.getDay() + 1)
export const addDays = (d, n) => new Date(d.getFullYear(), d.getMonth(), d.getDate() + n)
export const mondayOf = (d) => addDays(d, 2 - weekdayOf(d))
export const parseIso = (iso) => new Date(+iso.slice(0, 4), +iso.slice(5, 7) - 1, +iso.slice(8, 10))

/** "Chiều, tiết 1 - 3 (12:30 - 14:55)" khi chọn theo tiết, "18:00 - 20:30" khi chọn theo giờ. */
export function slotTime(s) {
  const time = `${hhmm(s.start_time)} - ${hhmm(s.end_time)}`
  if (s.period_from == null) return time
  const half = s.period_from <= 6 ? 'Sáng' : 'Chiều'
  const p = (n) => ((n - 1) % 6) + 1
  return `${half}, tiết ${p(s.period_from)} - ${p(s.period_to)} (${time})`
}

/** Các phòng học của lớp (theo lịch cố định), không lặp. */
export const roomsOf = (room) => [...new Set((room.schedules || []).map((s) => s.room))]

/**
 * Các buổi học trong ngày `iso` của những lớp đang hoạt động, xếp theo giờ:
 * kind = 'regular' (lịch cố định), 'cancelled' (buổi cố định đã được bù sang ngày khác), 'makeup' (học bù).
 */
export function sessionsOn(rooms, iso) {
  const wd = weekdayOf(parseIso(iso))
  const out = []
  for (const room of rooms) {
    if (room.status === 'ARCHIVED') continue
    const cancelled = (room.makeups || []).find((m) => m.replaces_date === iso)
    for (const s of room.schedules || []) {
      if (s.weekday === wd) out.push({ room, slot: s, kind: cancelled ? 'cancelled' : 'regular', makeup: cancelled })
    }
    for (const m of room.makeups || []) {
      if (m.session_date === iso) out.push({ room, slot: m, kind: 'makeup', makeup: m })
    }
  }
  return out.sort((a, b) => minutes(a.slot.start_time) - minutes(b.slot.start_time))
}

/** Chấm trên lịch tháng: cam = lịch cố định, đỏ = có buổi thay đổi, xanh = học bù. */
export function dayMarks(rooms, iso) {
  const kinds = new Set(sessionsOn(rooms, iso).map((x) => x.kind))
  return { regular: kinds.has('regular'), changed: kinds.has('cancelled'), makeup: kinds.has('makeup') }
}

/** Ngày học cố định của lớp từ `weeksBack` tuần trước tới `weeksAhead` tuần sau (để chọn buổi được bù). */
export function regularDates(room, today = new Date(), weeksBack = 4, weeksAhead = 12) {
  const days = new Set((room.schedules || []).map((s) => s.weekday))
  const out = []
  for (let i = -7 * weeksBack; i <= 7 * weeksAhead; i++) {
    const d = addDays(today, i)
    if (days.has(weekdayOf(d))) out.push(isoDate(d))
  }
  return out
}

// ---------------------------------------------------------------- Ô nhập một buổi học

export const blankSlot = (extra = {}) => ({
  mode: 'period', half: 'S', from: '1', to: '3', start: '07:00', end: '09:00', room: '', ...extra,
})

/** Buổi học từ API -> giá trị của ô nhập. */
export function slotToForm(s, extra = {}) {
  if (s.period_from == null) {
    return blankSlot({ mode: 'time', start: hhmm(s.start_time), end: hhmm(s.end_time), room: s.room, ...extra })
  }
  const off = s.period_from > 6 ? 6 : 0
  return blankSlot({ half: off ? 'C' : 'S', from: String(s.period_from - off), to: String(s.period_to - off), room: s.room, ...extra })
}

/** Ô nhập -> phần thời gian + phòng gửi lên API. */
export function slotToApi(v) {
  const room = v.room.trim().toUpperCase()
  if (v.mode === 'time') return { start_time: v.start, end_time: v.end, room }
  const off = v.half === 'C' ? 6 : 0
  return { period_from: +v.from + off, period_to: +v.to + off, room }
}

export const ROOM_RE = /^[A-Z0-9]{1,3}-[A-Z0-9]{1,5}$/

/** Lỗi của một buổi học (chuỗi rỗng nếu hợp lệ). */
export function slotError(v) {
  if (!ROOM_RE.test(v.room.trim().toUpperCase())) return 'Phòng học dạng tòa-phòng, ví dụ D5-106'
  if (v.mode === 'time') {
    if (!v.start || !v.end) return 'Chọn giờ bắt đầu và kết thúc'
    if (v.start >= v.end) return 'Giờ kết thúc phải sau giờ bắt đầu'
  } else if (+v.from > +v.to) return 'Tiết bắt đầu phải trước tiết kết thúc'
  return ''
}
