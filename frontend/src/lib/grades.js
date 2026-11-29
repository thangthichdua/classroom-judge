// Các mục điểm của lớp: mã dùng trong công thức, nhãn, và mục nào giảng viên nhập tay.

export const GRADE_ITEMS = [
  { k: 'tc', code: 'TC', label: 'Tích cực', manual: true },
  { k: 'bt', code: 'BT', label: 'Bài tập', hint: 'Tự tính từ điểm các bài tập đã giao' },
  { k: 'dd', code: 'DD', label: 'Điểm danh', manual: true, hint: 'Mặc định điểm tối đa' },
  { k: 'gk', code: 'GK', label: 'Thi giữa kì', manual: true },
  { k: 'ck', code: 'CK', label: 'Thi cuối kì', manual: true },
  { k: 'qt', code: 'QT', label: 'Quá trình', hint: 'Theo công thức của lớp' },
  { k: 'hp', code: 'HP', label: 'Học phần', hint: 'Theo công thức của lớp' },
]

export const defaultMaxes = () => Object.fromEntries(GRADE_ITEMS.map((i) => [`max_${i.k}`, '10']))

/** "7,5" hoặc "–" khi chưa có điểm; dùng dấu phẩy thập phân như bảng điểm của trường. */
export const showScore = (v) => (v == null ? '–' : String(Number(v)).replace('.', ','))

/** Ô nhập điểm -> giá trị gửi API: rỗng là xóa điểm (null), chấp nhận cả "7,5" lẫn "7.5"; sai thì undefined. */
export function parseScore(text) {
  const t = String(text).trim().replace(',', '.')
  if (t === '') return null
  return /^\d+(\.\d{1,2})?$/.test(t) ? t : undefined
}
