import sqlite3
import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_FILE = os.path.join(BASE_DIR, "maclaurin_app.db")

def init_db():
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS Exercises (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            week_id INTEGER NOT NULL,          
            topic_id INTEGER NOT NULL,         
            difficulty INTEGER NOT NULL,       
            function_text TEXT NOT NULL,       
            has_parameter BOOLEAN NOT NULL,    
            latex_template TEXT NOT NULL,      
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    try:
        cursor.execute("ALTER TABLE Exercises ADD COLUMN question_type TEXT DEFAULT 'Tự luận'")
        cursor.execute("ALTER TABLE Exercises ADD COLUMN options_template TEXT DEFAULT ''")
        cursor.execute("ALTER TABLE Exercises ADD COLUMN solution_logic TEXT DEFAULT ''")
    except sqlite3.OperationalError:
        pass
    conn.commit()
    conn.close()

def insert_exercise(week_id, topic_id, difficulty, function_text, has_parameter, latex_template, q_type="Tự luận", options="", logic=""):
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    cursor.execute('''
        INSERT INTO Exercises (week_id, topic_id, difficulty, function_text, has_parameter, latex_template, question_type, options_template, solution_logic)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
    ''', (week_id, topic_id, difficulty, function_text, has_parameter, latex_template, q_type, options, logic))
    conn.commit()
    conn.close()

def get_exercises_by_custom_filter(filter_type, selected_ids, diff, limit):
    if not selected_ids: return []
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    placeholders = ",".join(["?"] * len(selected_ids))
    params = selected_ids.copy() 
    base_col = "function_text, has_parameter, latex_template, question_type, options_template, solution_logic"
    
    if filter_type == "topic":
        query = f"SELECT {base_col} FROM Exercises WHERE topic_id IN ({placeholders})"
    else: 
        query = f"SELECT {base_col} FROM Exercises WHERE week_id IN ({placeholders})"

    if diff != "Tất cả":
        diff_val = int(diff.split(" - ")[0])
        query += " AND difficulty = ?"
        params.append(diff_val)

    query += " ORDER BY RANDOM() LIMIT ?"
    params.append(limit)
    cursor.execute(query, params)
    results = cursor.fetchall()
    conn.close()
    return results

def get_all_exercises():
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    cursor.execute('SELECT id, week_id, topic_id, difficulty, question_type, function_text FROM Exercises ORDER BY id DESC')
    rows = cursor.fetchall()
    conn.close()
    return rows

# --- HÀM BỊ QUÊN NAY ĐÃ ĐƯỢC THÊM LẠI VÀ NÂNG CẤP ---
def get_filtered_exercises(week="Tất cả", diff="Tất cả", sort_by="Mới nhất"):
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    
    # Lấy thêm cột question_type
    query = "SELECT id, week_id, topic_id, difficulty, question_type, function_text FROM Exercises WHERE 1=1"
    params = []
    
    if week != "Tất cả":
        query += " AND week_id = ?"
        params.append(int(week))
    if diff != "Tất cả":
        diff_val = int(diff.split(" - ")[0])
        query += " AND difficulty = ?"
        params.append(diff_val)
        
    if sort_by == "Mới nhất": query += " ORDER BY id DESC"
    elif sort_by == "Cũ nhất": query += " ORDER BY id ASC"
    elif sort_by == "Tuần (Tăng dần)": query += " ORDER BY week_id ASC, topic_id ASC"
    elif sort_by == "Độ khó (Tăng dần)": query += " ORDER BY difficulty ASC, week_id ASC"
        
    cursor.execute(query, params)
    rows = cursor.fetchall()
    conn.close()
    return rows
# ---------------------------------------------------

def get_exercise_by_id(ex_id):
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    cursor.execute('SELECT week_id, topic_id, difficulty, latex_template, question_type, options_template, solution_logic FROM Exercises WHERE id = ?', (ex_id,))
    row = cursor.fetchone()
    conn.close()
    return row

def update_exercise(ex_id, week_id, topic_id, difficulty, latex_template, q_type, options, logic):
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    cursor.execute('''
        UPDATE Exercises 
        SET week_id = ?, topic_id = ?, difficulty = ?, latex_template = ?, question_type = ?, options_template = ?, solution_logic = ?
        WHERE id = ?
    ''', (week_id, topic_id, difficulty, latex_template, q_type, options, logic, ex_id))
    conn.commit()
    conn.close()

def delete_exercise(ex_id):
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    cursor.execute('DELETE FROM Exercises WHERE id = ?', (ex_id,))
    conn.commit()
    conn.close()

if __name__ == "__main__":
    init_db()