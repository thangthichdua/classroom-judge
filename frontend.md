# Tự sửa lỗi nhỏ trong giao diện

Mọi thứ của giao diện web nằm trong thư mục **`frontend/src`**. Khi app đang chạy (bấm **startup**), lưu tệp là trình duyệt ở http://localhost:5173 tự cập nhật sau khoảng một giây, không cần khởi động lại.

## Cách tìm nhanh chỗ cần sửa

1. **Sửa chữ trên giao diện:** trong VS Code bấm `Ctrl+Shift+F`, tìm đúng đoạn chữ bạn thấy trên màn hình (ví dụ "Đã chia"). Kết quả dẫn thẳng tới tệp và dòng cần sửa.
2. **Sửa màu, khoảng cách, căn lề:** trên trình duyệt, chuột phải vào chỗ bị lỗi, chọn **Inspect** (hoặc bấm F12) để xem tên class của phần tử (ví dụ `grade-list__row`), rồi tìm tên class đó trong `frontend/src/styles/base.css`.

## Bản đồ thư mục

Các đường dẫn dưới đây tính từ `frontend/src`.

| Muốn sửa | Tệp |
|---|---|
| Màu, cỡ chữ, bo góc, khoảng cách dùng chung | `styles/tokens.css` (mọi mã màu đều nằm ở đây) |
| Bố cục, căn lề, kiểu dáng từng phần | `styles/base.css` |
| Nút, ô nhập, hộp thoại, tab, thẻ dùng chung | `components/ui.jsx` |
| Trang chủ (danh sách lớp, thời khóa biểu, việc cần làm, hộp thoại tạo lớp) | `pages/Home.jsx` |
| Trang lớp (tab bảng tin, bài tập, điểm danh, sinh viên) | `pages/Classroom.jsx` |
| Trang Thống kê điểm | `pages/Stats.jsx`, `components/Gradebook.jsx` |
| Cột Bảng điểm của sinh viên | `components/GradePanel.jsx` |
| Tên các mục điểm (Tích cực, Bài tập…) | `lib/grades.js` |
| Thời khóa biểu tuần/tháng | `components/Timetable.jsx` |
| Lịch học, học bù | `components/Schedule.jsx` |
| Bảng tin | `components/ClassFeed.jsx` |
| Điểm danh | `components/Attendance.jsx` |
| Giao assignment mới | `pages/CreateAssignment.jsx` |
| Trang một assignment | `pages/AssignmentGroup.jsx` |

## Lưu ý

- Trang **http://localhost:5173/styleguide** hiện toàn bộ nút, ô nhập, huy hiệu… dùng chung. Sửa `ui.jsx` hoặc `tokens.css` thì xem kết quả ở đó cho nhanh.
- Sửa màu trong `tokens.css` sẽ đổi màu ở mọi nơi dùng màu đó. Nếu chỉ muốn đổi một chỗ, hãy sửa class trong `base.css`.
- Sửa xong, chạy kiểm thử giao diện để chắc không làm hỏng gì (chạy ở thư mục gốc project):

  ```powershell
  npm --prefix frontend test
  ```

- Phần chữ do máy chủ trả về (ví dụ thông báo lỗi "Không có mục điểm HP…") nằm ở `backend/app`, không phải `frontend`. Sửa phần đó thì phải khởi động lại app (**terminate** rồi **startup**) mới thấy.
