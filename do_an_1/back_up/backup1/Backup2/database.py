import sqlite3
import os

# Lấy đường dẫn tuyệt đối của thư mục đang chứa file database.py
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
# Ghép tên file db vào đường dẫn đó
DB_FILE = os.path.join(BASE_DIR, "maclaurin_app.db")

def get_exercises_by_custom_filter(filter_type, selected_ids, diff, limit):
    """Lấy ngẫu nhiên 'limit' câu hỏi dựa trên NHIỀU Chủ đề/Tuần VÀ Độ khó."""
    if not selected_ids:
        return []
        
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()

    placeholders = ",".join(["?"] * len(selected_ids))
    params = selected_ids.copy() # Sao chép danh sách ID

    # Câu lệnh nền tảng
    if filter_type == "topic":
        query = f"SELECT function_text, has_parameter, latex_template FROM Exercises WHERE topic_id IN ({placeholders})"
    else: 
        query = f"SELECT function_text, has_parameter, latex_template FROM Exercises WHERE week_id IN ({placeholders})"

    # Xử lý ghép thêm điều kiện Độ khó (nếu có chọn)
    if diff != "Tất cả":
        diff_val = int(diff.split(" - ")[0])
        query += " AND difficulty = ?"
        params.append(diff_val)

    # Thêm chốt chặn Random và Limit
    query += " ORDER BY RANDOM() LIMIT ?"
    params.append(limit)
    
    cursor.execute(query, params)
    results = cursor.fetchall()
    conn.close()
    return results

def init_db():
    """Khởi tạo cơ sở dữ liệu và các bảng cần thiết."""
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()

    # Bảng lưu trữ các mẫu bài tập
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS Exercises (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            week_id INTEGER NOT NULL,          -- Từ 1 đến 15
            topic_id INTEGER NOT NULL,         -- Từ 1 đến 10
            difficulty INTEGER NOT NULL,       -- 1: Dễ, 2: Trung bình, 3: Khó
            function_text TEXT NOT NULL,       -- Chuỗi hàm, ví dụ: 'sin(x)', 'exp(x)'
            has_parameter BOOLEAN NOT NULL,    -- Có chứa tham số k hay không (0 hoặc 1)
            latex_template TEXT NOT NULL,      -- Mẫu đề bài dạng LaTeX (có đục lỗ để điền số)
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    conn.commit()
    conn.close()
    print("Đã khởi tạo database thành công!")

def get_exercises_by_custom_filter(filter_type, selected_ids, diff, limit):
    """Lấy ngẫu nhiên 'limit' câu hỏi dựa trên NHIỀU Chủ đề hoặc NHIỀU Tuần."""
    if not selected_ids:
        return []
        
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()

    # Tạo chuỗi dấu chấm hỏi tùy theo số lượng mục được chọn (VD: "?, ?, ?")
    placeholders = ",".join(["?"] * len(selected_ids))

    if filter_type == "topic":
        query = f"SELECT function_text, has_parameter, latex_template FROM Exercises WHERE topic_id IN ({placeholders}) ORDER BY RANDOM() LIMIT ?"
    else: # "week"
        query = f"SELECT function_text, has_parameter, latex_template FROM Exercises WHERE week_id IN ({placeholders}) ORDER BY RANDOM() LIMIT ?"

    # Gộp danh sách ID và giới hạn (limit) vào biến params để truyền cho SQLite
    params = selected_ids + [limit]
    
    cursor.execute(query, params)
    results = cursor.fetchall()
    conn.close()
    return results

def get_all_exercises():
    """Lấy toàn bộ danh sách câu hỏi để hiển thị lên bảng."""
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    # Chỉ lấy các cột cần thiết để xem nhanh
    cursor.execute('SELECT id, week_id, topic_id, difficulty, function_text FROM Exercises ORDER BY id DESC')
    rows = cursor.fetchall()
    conn.close()
    return rows

def get_filtered_exercises(week="Tất cả", diff="Tất cả", sort_by="Mới nhất"):
    """Lọc và sắp xếp câu hỏi theo yêu cầu từ giao diện."""
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    
    # Câu lệnh SQL động
    query = "SELECT id, week_id, topic_id, difficulty, function_text FROM Exercises WHERE 1=1"
    params = []
    
    # Xử lý điều kiện lọc
    if week != "Tất cả":
        query += " AND week_id = ?"
        params.append(int(week))
        
    if diff != "Tất cả":
        diff_val = int(diff.split(" - ")[0]) # Cắt lấy số 1, 2 hoặc 3
        query += " AND difficulty = ?"
        params.append(diff_val)
        
    # Xử lý điều kiện sắp xếp
    if sort_by == "Mới nhất":
        query += " ORDER BY id DESC"
    elif sort_by == "Cũ nhất":
        query += " ORDER BY id ASC"
    elif sort_by == "Tuần (Tăng dần)":
        query += " ORDER BY week_id ASC, topic_id ASC"
    elif sort_by == "Độ khó (Tăng dần)":
        query += " ORDER BY difficulty ASC, week_id ASC"
        
    cursor.execute(query, params)
    rows = cursor.fetchall()
    conn.close()
    return rows

def delete_exercise(ex_id):
    """Xóa một câu hỏi dựa vào ID."""
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    cursor.execute('DELETE FROM Exercises WHERE id = ?', (ex_id,))
    conn.commit()
    conn.close()

def insert_exercise(week_id, topic_id, difficulty, function_text, has_parameter, latex_template):
    """Thêm một bài tập mới vào database."""
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    
    cursor.execute('''
        INSERT INTO Exercises (week_id, topic_id, difficulty, function_text, has_parameter, latex_template)
        VALUES (?, ?, ?, ?, ?, ?)
    ''', (week_id, topic_id, difficulty, function_text, has_parameter, latex_template))
    
    conn.commit()
    conn.close()

def get_exercise_by_id(ex_id):
    """Lấy toàn bộ thông tin chi tiết của 1 câu hỏi dựa vào ID."""
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    # Chỉ lấy Tuần, Chủ đề, Độ khó và Mẫu LaTeX đục lỗ như bạn yêu cầu
    cursor.execute('SELECT week_id, topic_id, difficulty, latex_template FROM Exercises WHERE id = ?', (ex_id,))
    row = cursor.fetchone()
    conn.close()
    return row

def update_exercise(ex_id, week_id, topic_id, difficulty, latex_template):
    """Cập nhật dữ liệu mới vào CSDL."""
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    cursor.execute('''
        UPDATE Exercises 
        SET week_id = ?, topic_id = ?, difficulty = ?, latex_template = ?
        WHERE id = ?
    ''', (week_id, topic_id, difficulty, latex_template, ex_id))
    conn.commit()
    conn.close()

if __name__ == "__main__":
    init_db()