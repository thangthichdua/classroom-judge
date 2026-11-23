import sqlite3
import os
import json

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_FILE = os.path.join(BASE_DIR, "maclaurin_app.db")

def seed_database():
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()

    print("1. Đang xóa dọn CSDL cũ...")
    cursor.execute("DROP TABLE IF EXISTS Exercises")

    print("2. Đang khởi tạo cấu trúc Bảng mới...")
    cursor.execute('''
        CREATE TABLE Exercises (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            week_id INTEGER NOT NULL,          
            topic_id INTEGER NOT NULL,         
            difficulty INTEGER NOT NULL,       
            function_text TEXT NOT NULL,       
            has_parameter BOOLEAN NOT NULL,    
            latex_template TEXT NOT NULL,      
            question_type TEXT DEFAULT 'Tự luận',
            options_template TEXT DEFAULT '',
            solution_logic TEXT DEFAULT '',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    # Bộ dữ liệu mẫu chuẩn HUST (10 câu)
    seed_data = [
        # --- CÂU TỰ LUẬN ---
        (1, 1, 1, "1 / (n*(n+1))", 0, r"Tính tổng của chuỗi số: $\sum_{n=1}^{\infty} {f_x}$", "Tự luận", "", ""),
        (2, 2, 1, "1 / (n**2 + 5*n + 4)", 0, r"Xét sự hội tụ và tính tổng (nếu có) của chuỗi: $\sum_{n=1}^{\infty} {f_x}$", "Tự luận", "", ""),
        (7, 7, 3, "((n + 1) / (2*n + 3))**n * x**n", 0, r"Tìm miền hội tụ của chuỗi lũy thừa: $\sum_{n=1}^{\infty} {f_x}$", "Tự luận", "", ""),
        (9, 9, 2, "1 / (x**2 - 5*x + 6)", 0, r"Khai triển hàm số $y = {f_x}$ thành chuỗi Maclaurin.", "Tự luận", "", ""),
        
        # --- CÂU TRẮC NGHIỆM ---
        (3, 3, 2, "(-1)**n / sqrt(n + 1)", 0, r"Khẳng định nào sau đây là đúng với chuỗi $\sum_{n=1}^{\infty} {f_x}$?", "Trắc nghiệm 1 ĐÁ", 
         json.dumps({"A": "Hội tụ tuyệt đối", "B": "Phân kỳ", "C": "Bán hội tụ", "D": "Tổng bằng 0", "correct": "C"}, ensure_ascii=False), ""),
         
        (2, 2, 2, "(3*n + 2) / (n**3 + 5*n + 1)", 0, r"Cho chuỗi dương $\sum_{n=1}^{\infty} {f_x}$. Khẳng định ĐÚNG là:", "Trắc nghiệm 1 ĐÁ", 
         json.dumps({"A": r"Phân kỳ vì $u_n \sim \frac{3}{n}$", "B": r"Hội tụ vì $u_n \sim \frac{3}{n^2}$", "C": "Phân kỳ theo D'Alembert", "D": "Hội tụ theo Cauchy", "correct": "B"}, ensure_ascii=False), ""),
         
        (2, 2, 2, "2**n / factorial(n)", 0, r"Tính giới hạn $D = \lim_{n \to \infty} \frac{u_{n+1}}{u_n}$ của chuỗi $\sum_{n=1}^{\infty} {f_x}$:", "Trắc nghiệm 1 ĐÁ", 
         json.dumps({"A": "D = 2, phân kỳ", "B": "D = 1, chưa kết luận", "C": "D = 0, hội tụ", "D": "D = 1/2, hội tụ", "correct": "C"}, ensure_ascii=False), ""),
         
        (2, 2, 2, "((3*n + 1) / (2*n + 5))**n", 0, r"Áp dụng tiêu chuẩn Cauchy cho $\sum_{n=1}^{\infty} {f_x}$ ta có:", "Trắc nghiệm 1 ĐÁ", 
         json.dumps({"A": "Giới hạn 3/2 > 1 (Phân kỳ)", "B": "Giới hạn 2/3 < 1 (Hội tụ)", "C": "Giới hạn 1 (Chưa kết luận)", "D": "Giới hạn 0 < 1 (Hội tụ)", "correct": "A"}, ensure_ascii=False), ""),
         
        (2, 2, 2, "1 / (n * log(n)**2)", 0, r"Dựa vào TC tích phân, chuỗi $\sum_{n=2}^{\infty} {f_x}$ hội tụ hay phân kỳ?", "Trắc nghiệm 1 ĐÁ", 
         json.dumps({"A": "Phân kỳ vì Tích phân = vô cùng", "B": "Hội tụ vì Tích phân hữu hạn", "C": "Phân kỳ vì $u_n$ không tiến về 0", "D": "Hội tụ vì $u_n$ tiến về 0", "correct": "B"}, ensure_ascii=False), ""),
         
        (11, 11, 2, "x", 0, r"Hệ số Fourier $a_0$ của hàm $f(x) = {f_x}$ trên $(-\pi, \pi)$ là:", "Trắc nghiệm 1 ĐÁ", 
         json.dumps({"A": r"\pi", "B": "0", "C": r"2\pi", "D": "1", "correct": "B"}, ensure_ascii=False), ""),
    ]

    print("3. Đang gieo mầm (Seeding) dữ liệu...")
    for row in seed_data:
        cursor.execute('''
            INSERT INTO Exercises (week_id, topic_id, difficulty, function_text, has_parameter, latex_template, question_type, options_template, solution_logic)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', row)

    conn.commit()
    conn.close()
    print("HOÀN TẤT! CSDL đã được làm sạch và nạp 10 câu hỏi chuẩn.")

if __name__ == "__main__":
    seed_database()