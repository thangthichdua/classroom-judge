import { Link } from 'react-router-dom'
import { EmptyState } from '../components/ui.jsx'

export default function NotFound() {
  return (
    <div className="page">
      <EmptyState
        title="Không có trang này"
        text="Đường dẫn có thể đã cũ, hoặc bạn không có quyền xem nội dung này."
        action={
          <Link className="btn btn--primary" to="/">
            Về trang chủ
          </Link>
        }
      />
    </div>
  )
}
