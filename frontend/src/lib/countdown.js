// Đếm ngược sau khi bị giới hạn tần suất (429 + Retry-After). Tính theo mốc thời gian đích chứ không
// trừ dần từng giây, nên tab bị trình duyệt làm chậm (chạy nền) vẫn đếm đúng.
import { useEffect, useRef, useState } from 'react'

export const secondsLeft = (deadline, now) => Math.max(0, Math.ceil((deadline - now) / 1000))

export function createCountdown(onTick, { now = () => Date.now() } = {}) {
  let timer = null
  let deadline = 0
  const stop = () => {
    clearInterval(timer)
    timer = null
  }
  const tick = () => {
    const left = secondsLeft(deadline, now())
    onTick(left)
    if (left === 0) stop()
  }
  return {
    start(seconds) {
      stop()
      deadline = now() + seconds * 1000
      tick()
      if (seconds > 0) timer = setInterval(tick, 250)
    },
    stop,
  }
}

/** [số giây còn lại, bắt đầu(giây)] */
export function useCountdown() {
  const [left, setLeft] = useState(0)
  const ref = useRef(null)
  ref.current ??= createCountdown(setLeft)
  useEffect(() => () => ref.current.stop(), [])
  return [left, (s) => ref.current.start(s)]
}
