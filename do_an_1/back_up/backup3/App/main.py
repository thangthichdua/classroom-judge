import sympy as sp
import os
import subprocess
import customtkinter as ctk
from tkinter import filedialog, messagebox
from template_builder import TemplateBuilderIDE
import configparser
import database
import math_engine
import io
import matplotlib
import matplotlib.pyplot as plt
from PIL import Image

matplotlib.use("Agg") # Chạy render ngầm, không mở popup
from tkinter import ttk  # Thêm dòng này để vẽ Bảng (Treeview)

# --- BỘ NHỚ CẤU HÌNH ---
CONFIG_FILE = "settings.ini"
config = configparser.ConfigParser()

def save_config(section, key, value):
    if not config.has_section(section): config.add_section(section)
    config.set(section, key, value)
    with open(CONFIG_FILE, 'w', encoding='utf-8') as f: config.write(f)


# --- GIAO DIỆN CHÍNH ---
class HustMathApp(ctk.CTk):

    def setup_db_tab(self):
        """Tab 3: Quản lý, Lọc và Sắp xếp CSDL"""
        ctk.CTkLabel(self.tab_db, text="QUẢN TRỊ NGÂN HÀNG CÂU HỎI", font=("Arial", 20, "bold")).pack(pady=10)

        filter_frame = ctk.CTkFrame(self.tab_db)
        filter_frame.pack(fill="x", padx=20, pady=(0, 10))

        ctk.CTkLabel(filter_frame, text="Tuần:").pack(side="left", padx=(15, 5), pady=10)
        self.cb_filter_week = ctk.CTkComboBox(filter_frame, values=["Tất cả"] + [str(i) for i in range(1, 16)], width=80)
        self.cb_filter_week.pack(side="left", padx=5, pady=10)

        ctk.CTkLabel(filter_frame, text="Độ khó:").pack(side="left", padx=(15, 5), pady=10)
        self.cb_filter_diff = ctk.CTkComboBox(filter_frame, values=["Tất cả", "1 - Dễ", "2 - Trung bình", "3 - Khó"], width=110)
        self.cb_filter_diff.pack(side="left", padx=5, pady=10)

        ctk.CTkLabel(filter_frame, text="Sắp xếp:").pack(side="left", padx=(15, 5), pady=10)
        self.cb_sort = ctk.CTkComboBox(filter_frame, values=["Mới nhất", "Cũ nhất", "Tuần (Tăng dần)", "Độ khó (Tăng dần)"], width=140)
        self.cb_sort.pack(side="left", padx=5, pady=10)

        ctk.CTkButton(filter_frame, text="Áp dụng", fg_color="#F39C12", hover_color="#D68910", width=80, command=self.load_db_data).pack(side="right", padx=15, pady=10)

        table_frame = ctk.CTkFrame(self.tab_db)
        table_frame.pack(fill="both", expand=True, padx=20, pady=5)

        style = ttk.Style()
        style.theme_use("default")
        style.configure("Treeview", background="#2b2b2b", foreground="white", rowheight=30, fieldbackground="#2b2b2b", borderwidth=0)
        style.map('Treeview', background=[('selected', '#1f538d')])
        style.configure("Treeview.Heading", background="#1f538d", foreground="white", font=('Arial', 11, 'bold'))

        # Thêm cột Loại câu hỏi (q_type)
        columns = ("id", "week", "topic", "diff", "q_type", "func")
        self.tree = ttk.Treeview(table_frame, columns=columns, show="headings", height=15)
        
        self.tree.heading("id", text="ID")
        self.tree.heading("week", text="Tuần")
        self.tree.heading("topic", text="Chủ đề")
        self.tree.heading("diff", text="Độ khó")
        self.tree.heading("q_type", text="Loại câu hỏi")
        self.tree.heading("func", text="Hàm f(x)")
        
        self.tree.column("id", width=40, anchor="center")
        self.tree.column("week", width=50, anchor="center")
        self.tree.column("topic", width=70, anchor="center")
        self.tree.column("diff", width=80, anchor="center")
        self.tree.column("q_type", width=130, anchor="center") # Kích thước cột mới
        self.tree.column("func", width=300, anchor="w")
        
        self.tree.pack(side="left", fill="both", expand=True)
        
        scrollbar = ttk.Scrollbar(table_frame, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscroll=scrollbar.set)
        scrollbar.pack(side="right", fill="y")

        btn_frame = ctk.CTkFrame(self.tab_db, fg_color="transparent")
        btn_frame.pack(fill="x", padx=20, pady=10)
        ctk.CTkButton(btn_frame, text="Làm mới bảng", command=self.load_db_data).pack(side="left", padx=10)
        ctk.CTkButton(btn_frame, text="Xóa câu đã chọn", fg_color="#E74C3C", hover_color="#C0392B", command=self.delete_selected).pack(side="right", padx=10)
        ctk.CTkButton(btn_frame, text="Chỉnh sửa câu đã chọn", fg_color="#3498DB", hover_color="#2980B9", command=self.edit_selected).pack(side="right", padx=10)

        self.after(500, self.load_db_data)

    def load_db_data(self):
        """Kéo dữ liệu từ SQLite (đã qua bộ lọc) đổ vào bảng"""
        for row in self.tree.get_children():
            self.tree.delete(row)
            
        try:
            week_val = self.cb_filter_week.get()
            diff_val = self.cb_filter_diff.get()
            sort_val = self.cb_sort.get()

            # Gọi database với bộ lọc
            rows = database.get_filtered_exercises(week=week_val, diff=diff_val, sort_by=sort_val)
            
            if not rows: return

            diff_map = {1: "Dễ", 2: "Trung bình", 3: "Khó"}

            for r in rows:
                # Unpack 6 biến thay vì 5 như cũ
                row_id, week, topic, diff, q_type, func = r
                topic_str = f"CĐ {topic}"
                diff_str = diff_map.get(diff, str(diff))
                
                # Chèn vào bảng
                self.tree.insert("", "end", values=(row_id, week, topic_str, diff_str, q_type, func))
                
        except Exception as e:
            from tkinter import messagebox
            messagebox.showerror("Lỗi Truy Xuất CSDL", f"Không thể lấy dữ liệu. Nguyên nhân:\n{e}")
    
    def delete_selected(self):
        """Xóa câu hỏi đang được chọn trong bảng"""
        selected_item = self.tree.selection()
        if not selected_item:
            return messagebox.showwarning("Cảnh báo", "Hãy click chọn một câu hỏi trong bảng để xóa!")
        
        if messagebox.askyesno("Xác nhận", "Bạn có chắc chắn muốn xóa câu hỏi này khỏi CSDL?"):
            for item in selected_item:
                # Lấy ID (nằm ở cột đầu tiên, index 0)
                ex_id = self.tree.item(item, "values")[0]
                database.delete_exercise(ex_id)
                self.tree.delete(item)
            messagebox.showinfo("Thành công", "Đã xóa câu hỏi khỏi ngân hàng!")

    def edit_selected(self):
        """Mở cửa sổ Popup để chỉnh sửa câu hỏi (Hỗ trợ hệ thống Động & Logic mới)"""
        selected_item = self.tree.selection()
        if not selected_item: return messagebox.showwarning("Cảnh báo", "Hãy click chọn một câu hỏi!")
        if len(selected_item) > 1: return messagebox.showwarning("Cảnh báo", "Chỉ có thể chỉnh sửa 1 câu!")

        ex_id = self.tree.item(selected_item[0], "values")[0]
        
        # Dùng SQL trực tiếp để đảm bảo lấy đủ 8 trường (bao gồm cả function_text)
        import sqlite3
        import database
        import json
        
        try:
            conn = sqlite3.connect(database.DB_FILE)
            cursor = conn.cursor()
            cursor.execute('SELECT week_id, topic_id, difficulty, latex_template, question_type, options_template, solution_logic, function_text FROM Exercises WHERE id = ?', (ex_id,))
            row = cursor.fetchone()
            conn.close()
        except Exception as e:
            return messagebox.showerror("Lỗi CSDL", f"Không thể lấy dữ liệu: {e}")

        if not row: return messagebox.showerror("Lỗi", "Không tìm thấy dữ liệu!")
        
        old_week, old_topic, old_diff, old_latex, old_qtype, old_opts_json, old_logic, old_func_text = row

        # --- GIAO DIỆN CỬA SỔ EDIT ---
        edit_win = ctk.CTkToplevel(self)
        edit_win.title(f"Chỉnh sửa Câu hỏi ID: {ex_id}")
        edit_win.geometry("800x750")
        edit_win.attributes('-topmost', True)

        scroll = ctk.CTkScrollableFrame(edit_win)
        scroll.pack(fill="both", expand=True, padx=20, pady=10)

        # 1. METADATA
        frame_meta = ctk.CTkFrame(scroll, fg_color="transparent")
        frame_meta.pack(fill="x", pady=5)
        
        ctk.CTkLabel(frame_meta, text="Tuần:").grid(row=0, column=0, padx=5, pady=5, sticky="e")
        cb_week = ctk.CTkComboBox(frame_meta, values=[str(i) for i in range(1, 16)], width=80)
        cb_week.set(str(old_week))
        cb_week.grid(row=0, column=1, padx=5, pady=5, sticky="w")

        ctk.CTkLabel(frame_meta, text="Độ khó:").grid(row=0, column=2, padx=5, pady=5, sticky="e")
        diff_list = ["1 - Dễ", "2 - Trung bình", "3 - Khó"]
        cb_diff = ctk.CTkComboBox(frame_meta, values=diff_list, width=120)
        cb_diff.set(diff_list[old_diff - 1])
        cb_diff.grid(row=0, column=3, padx=5, pady=5, sticky="w")

        ctk.CTkLabel(frame_meta, text="Loại câu:").grid(row=0, column=4, padx=5, pady=5, sticky="e")
        cb_qtype = ctk.CTkComboBox(frame_meta, values=["Tự luận", "Trắc nghiệm 1 ĐÁ", "Trắc nghiệm Nhiều ĐÁ", "Trắc nghiệm Logic"], width=170)
        cb_qtype.set(old_qtype if old_qtype else "Tự luận")
        cb_qtype.grid(row=0, column=5, padx=5, pady=5, sticky="w")

        ctk.CTkLabel(frame_meta, text="Chủ đề:").grid(row=1, column=0, padx=5, pady=5, sticky="e")
        topic_str = [t for t in self.topic_list if t.startswith(str(old_topic) + " - ")][0]
        cb_topic = ctk.CTkComboBox(frame_meta, values=self.topic_list, width=450)
        cb_topic.set(topic_str)
        cb_topic.grid(row=1, column=1, columnspan=5, padx=5, pady=5, sticky="w")

        # 2. KHUNG THAM SỐ (JSON) VÀ LATEX
        ctk.CTkLabel(scroll, text="Khai báo tham số (Chuỗi JSON):", anchor="w").pack(fill="x", pady=(10, 0))
        txt_func = ctk.CTkTextbox(scroll, height=60, font=("Consolas", 13))
        txt_func.pack(fill="x", pady=2)
        txt_func.insert("0.0", old_func_text if old_func_text else "")

        ctk.CTkLabel(scroll, text="Biểu thức LaTeX:", anchor="w").pack(fill="x", pady=(10, 0))
        txt_latex = ctk.CTkTextbox(scroll, height=80, font=("Consolas", 14))
        txt_latex.pack(fill="x", pady=2)
        txt_latex.insert("0.0", old_latex if old_latex else "")

        # 3. KHUNG ĐỘNG (TỰ LUẬN / TRẮC NGHIỆM / LOGIC)
        dynamic_frame = ctk.CTkFrame(scroll, fg_color="transparent")
        dynamic_frame.pack(fill="x", pady=10)

        # 3.1 Khung Tự luận
        sol_frame = ctk.CTkFrame(dynamic_frame, fg_color="transparent")
        ctk.CTkLabel(sol_frame, text="HD Chấm Tự Luận:", anchor="w").pack(fill="x")
        txt_sol = ctk.CTkTextbox(sol_frame, height=60)
        txt_sol.pack(fill="x", pady=5)
        txt_sol.insert("0.0", old_logic if old_logic else "")

        # 3.2 Khung Logic
        logic_frame = ctk.CTkFrame(dynamic_frame, fg_color="transparent")
        ctk.CTkLabel(logic_frame, text="Tập đáp án khả thi (Ans Pool):", text_color="#E67E22", anchor="w").pack(fill="x")
        ent_pool = ctk.CTkEntry(logic_frame)
        ent_pool.pack(fill="x", pady=5)
        ctk.CTkLabel(logic_frame, text="Quy tắc chọn (Logic Rule):", text_color="#E67E22", anchor="w").pack(fill="x", pady=(5,0))
        txt_rule = ctk.CTkTextbox(logic_frame, height=80, font=("Consolas", 13))
        txt_rule.pack(fill="x", pady=5)

        # 3.3 Khung Trắc nghiệm thường
        opts_frame = ctk.CTkFrame(dynamic_frame, fg_color="transparent")
        opts_grid = ctk.CTkFrame(opts_frame, fg_color="transparent")
        opts_grid.pack(fill="x", pady=5)
        
        opt_entries = {}
        opt_widgets = []

        def add_opt(char_val="", txt_val=""):
            curr = len(opt_entries)
            if curr >= 26: return
            char = chr(65 + curr) if not char_val else char_val
            row, col = curr // 2, (curr % 2) * 2
            lbl = ctk.CTkLabel(opts_grid, text=f"{char}:")
            lbl.grid(row=row, column=col, sticky="e", padx=(0, 5), pady=5)
            ent = ctk.CTkEntry(opts_grid, width=280)
            ent.grid(row=row, column=col+1, sticky="w", padx=(0, 20), pady=5)
            ent.insert(0, txt_val)
            opt_entries[char] = ent
            opt_widgets.append((char, lbl, ent))

        def remove_opt():
            if len(opt_widgets) > 2:
                char, lbl, ent = opt_widgets.pop()
                lbl.destroy()
                ent.destroy()
                del opt_entries[char]

        btn_mcq_frame = ctk.CTkFrame(opts_frame, fg_color="transparent")
        btn_mcq_frame.pack(anchor="w", pady=(0, 5))
        ctk.CTkButton(btn_mcq_frame, text="+ Thêm đáp án", width=100, fg_color="#8E44AD", command=add_opt).pack(side="left", padx=(0, 10))
        ctk.CTkButton(btn_mcq_frame, text="- Xóa đáp án cuối", width=100, fg_color="#C0392B", command=remove_opt).pack(side="left")

        ctk.CTkLabel(opts_frame, text="Đáp án ĐÚNG (A, B...):", anchor="w").pack(fill="x", pady=(10,0))
        ent_correct = ctk.CTkEntry(opts_frame, width=280)
        ent_correct.pack(anchor="w", pady=5)

        # --- XỬ LÝ ẨN/HIỆN KHUNG ---
        def toggle_frames(choice):
            sol_frame.pack_forget()
            logic_frame.pack_forget()
            opts_frame.pack_forget()
            if choice == "Trắc nghiệm Logic": logic_frame.pack(fill="x")
            elif "Trắc nghiệm" in choice: opts_frame.pack(fill="x")
            else: sol_frame.pack(fill="x")

        cb_qtype.configure(command=toggle_frames)
        toggle_frames(old_qtype if old_qtype else "Tự luận")

        # --- ĐỔ DỮ LIỆU CŨ VÀO KHUNG ĐỘNG ---
        if old_opts_json:
            try:
                opts_dict = json.loads(old_opts_json)
                if opts_dict.get("is_logic_pool"):
                    ent_pool.insert(0, ", ".join(opts_dict.get("ans_pool", [])))
                    txt_rule.insert("0.0", opts_dict.get("logic_rule", ""))
                else:
                    for char in [chr(65+i) for i in range(26)]:
                        if char in opts_dict: add_opt(char, opts_dict[char])
                    ent_correct.insert(0, opts_dict.get("correct", ""))
            except: pass
        
        if len(opt_entries) == 0:
            for _ in range(4): add_opt() # Mặc định khởi tạo 4 ô nếu rỗng

        # --- HÀM LƯU VÀ CẬP NHẬT CSDL ---
        def save_edit():
            new_week = int(cb_week.get())
            new_topic = int(cb_topic.get().split(" - ")[0])
            new_diff = int(cb_diff.get().split(" - ")[0])
            new_latex = txt_latex.get("0.0", "end").strip()
            new_qtype = cb_qtype.get()
            new_func = txt_func.get("0.0", "end").strip()
            
            new_opts_json = ""
            new_sol = ""

            if new_qtype == "Trắc nghiệm Logic":
                opts = {
                    "is_logic_pool": True,
                    "ans_pool": [x.strip() for x in ent_pool.get().split(",")],
                    "logic_rule": txt_rule.get("0.0", "end").strip()
                }
                new_opts_json = json.dumps(opts, ensure_ascii=False)
            elif "Trắc nghiệm" in new_qtype:
                opts = {}
                for char, ent in opt_entries.items():
                    val = ent.get().strip()
                    if val: opts[char] = val
                opts["correct"] = ent_correct.get().strip()
                new_opts_json = json.dumps(opts, ensure_ascii=False)
            else:
                new_sol = txt_sol.get("0.0", "end").strip()

            try:
                conn = sqlite3.connect(database.DB_FILE)
                cursor = conn.cursor()
                cursor.execute('''
                    UPDATE Exercises 
                    SET week_id = ?, topic_id = ?, difficulty = ?, function_text = ?, latex_template = ?, question_type = ?, options_template = ?, solution_logic = ?
                    WHERE id = ?
                ''', (new_week, new_topic, new_diff, new_func, new_latex, new_qtype, new_opts_json, new_sol, ex_id))
                conn.commit()
                conn.close()
                
                messagebox.showinfo("Thành công", "Đã cập nhật câu hỏi!", parent=edit_win)
                edit_win.destroy()
                self.load_db_data()
            except Exception as e:
                messagebox.showerror("Lỗi CSDL", f"Lỗi trong quá trình cập nhật: {e}", parent=edit_win)

        ctk.CTkButton(edit_win, text="💾 LƯU THAY ĐỔI", font=("Arial", 14, "bold"), height=45, fg_color="#27AE60", hover_color="#2ECC71", command=save_edit).pack(pady=15)

    def __init__(self):
        super().__init__()
        self.title("HUST Math Exam Generator")
        self.geometry("850x850") 
        ctk.set_appearance_mode("system")

        # Load Paths
        config.read(CONFIG_FILE, encoding='utf-8')
        self.path_de = ctk.StringVar(value=config.get('Paths', 'de', fallback=os.getcwd()))
        self.path_da = ctk.StringVar(value=config.get('Paths', 'da', fallback=os.getcwd()))
        
        # --- CHÈN DANH SÁCH CHỦ ĐỀ VÀO ĐÂY ---
        self.topic_list = [
            "1 - Đại cương về chuỗi số", "2 - Chuỗi số dương", "3 - Chuỗi số có số hạng có dấu bất kỳ",
            "4 - Chuỗi luỹ thừa", "5 - Chuỗi Fourier", "6 - PTVP cấp một",
            "7 - PTVP cấp hai (đến hết PTVPTT thuần nhất)", "8 - PTVPTT cấp 2 không thuần nhất và Hệ PTVP cấp 1",
            "9 - Biến đổi Laplace, BĐ Laplace của đạo hàm và tích phân", "10 - Phép tịnh tiến, đạo hàm và tích phân của phép BĐ"
        ]
        # Tạo Tabview
        self.tabview = ctk.CTkTabview(self)
        self.tabview.pack(fill="both", expand=True, padx=10, pady=10)

        self.tab_gen = self.tabview.add("Tạo Đề Thi")
        self.tab_edit = self.tabview.add("Nhập câu hỏi")
        self.tab_db = self.tabview.add("Ngân hàng câu hỏi")

        self.setup_generator_tab()
        self.setup_editor_tab()
        self.setup_db_tab()

        if os.path.exists("logo.ico"):
            self.after(200, lambda: self.iconbitmap("logo.ico"))

    def setup_generator_tab(self):
        """Tab 1: Sinh đề thi đa năng (Có chọn Độ khó)"""
        ctk.CTkLabel(self.tab_gen, text="TẠO ĐỀ THI TỪ NGÂN HÀNG", font=("Arial", 22, "bold")).pack(pady=10)

        cfg_frame = ctk.CTkFrame(self.tab_gen)
        cfg_frame.pack(fill="both", expand=True, padx=20, pady=10)

        # 1. Radio chọn Chế độ và Chọn Độ khó
        mode_frame = ctk.CTkFrame(cfg_frame, fg_color="transparent")
        mode_frame.pack(fill="x", pady=5)
        
        ctk.CTkLabel(mode_frame, text="Chế độ:").pack(side="left", padx=10)
        self.gen_mode_var = ctk.StringVar(value="topic")
        ctk.CTkRadioButton(mode_frame, text="Theo Chủ đề", variable=self.gen_mode_var, value="topic", command=self.update_gen_options).pack(side="left", padx=5)
        ctk.CTkRadioButton(mode_frame, text="Theo Tuần", variable=self.gen_mode_var, value="week", command=self.update_gen_options).pack(side="left", padx=(5, 20))

        # Thêm ô chọn Độ khó vào cùng hàng
        ctk.CTkLabel(mode_frame, text="Độ khó:").pack(side="left", padx=5)
        self.cb_gen_diff = ctk.CTkComboBox(mode_frame, values=["Tất cả", "1 - Dễ", "2 - Trung bình", "3 - Khó"], width=120)
        self.cb_gen_diff.pack(side="left", padx=5)

        # 2. Khung chứa danh sách Checkbox có thanh cuộn (Multi-select)
        chk_top_frame = ctk.CTkFrame(cfg_frame, fg_color="transparent")
        chk_top_frame.pack(fill="x", padx=10, pady=(10, 0))
        
        ctk.CTkLabel(chk_top_frame, text="Chọn nội dung:").pack(side="left")
        
        ctk.CTkButton(chk_top_frame, text="Bỏ chọn tất cả", width=90, height=24, fg_color="#7F8C8D", hover_color="#95A5A6", command=self.deselect_all_gen).pack(side="right", padx=5)
        ctk.CTkButton(chk_top_frame, text="Chọn tất cả", width=80, height=24, fg_color="#27AE60", hover_color="#2ECC71", command=self.select_all_gen).pack(side="right", padx=5)

        self.gen_scroll = ctk.CTkScrollableFrame(cfg_frame, height=180)
        self.gen_scroll.pack(fill="x", padx=10, pady=5)
        self.gen_checkboxes = {} 

        self.update_gen_options() 

        # 3. Khung số lượng và Mã đề
        num_frame = ctk.CTkFrame(cfg_frame, fg_color="transparent")
        num_frame.pack(fill="x", pady=10)
        ctk.CTkLabel(num_frame, text="Tổng số câu:").pack(side="left", padx=10)
        self.ent_num = ctk.CTkEntry(num_frame, width=60)
        self.ent_num.insert(0, "5")
        self.ent_num.pack(side="left")
        
        ctk.CTkLabel(num_frame, text="Mã đề:").pack(side="left", padx=(30, 10))
        self.ent_code = ctk.CTkEntry(num_frame, width=60)
        self.ent_code.insert(0, "101")
        self.ent_code.pack(side="left")

        # 4. Khung chọn đường dẫn
        self.p_frame = ctk.CTkFrame(self.tab_gen)
        self.p_frame.pack(fill="x", padx=20, pady=10)
        ctk.CTkButton(self.p_frame, text="Chọn nơi lưu ĐỀ", command=lambda: self.set_path('de')).grid(row=0, column=0, pady=10, padx=10)
        ctk.CTkLabel(self.p_frame, textvariable=self.path_de, font=("Arial", 10)).grid(row=0, column=1)

        # 5. Nút thực hiện
        ctk.CTkButton(self.tab_gen, text="XUẤT PDF NGAY", height=50, font=("Arial", 16, "bold"), fg_color="#1f538d", command=self.run_generate).pack(pady=20)
        
    def select_all_gen(self):
        """Tích chọn tất cả các ô trong danh sách hiện tại"""
        for var in self.gen_checkboxes.values():
            var.set(True)

    def deselect_all_gen(self):
        """Bỏ chọn tất cả các ô trong danh sách hiện tại"""
        for var in self.gen_checkboxes.values():
            var.set(False)

    def update_gen_options(self):
        """Hàm tự động vẽ lại danh sách Checkbox khi đổi chế độ Tuần/Chủ đề"""
        # Xóa trắng khung scroll cũ
        for widget in self.gen_scroll.winfo_children():
            widget.destroy()
        self.gen_checkboxes.clear()

        # Lấy danh sách dựa trên chế độ đang chọn
        mode = self.gen_mode_var.get()
        if mode == "topic":
            items = self.topic_list
        else:
            items = [f"Tuần {i}" for i in range(1, 16)]

        # Vẽ lại Checkbox (chia thành 2 cột cho đẹp)
        for i, item_text in enumerate(items):
            var = ctk.BooleanVar(value=False)
            chk = ctk.CTkCheckBox(self.gen_scroll, text=item_text, variable=var)
            chk.grid(row=i//2, column=i%2, padx=10, pady=5, sticky="w")
            self.gen_checkboxes[item_text] = var

    def run_generate(self):
        try:
            mode = self.gen_mode_var.get()
            diff_val = self.cb_gen_diff.get()
            
            selected_items = [text for text, var in self.gen_checkboxes.items() if var.get()]
            if not selected_items:
                from tkinter import messagebox
                return messagebox.showwarning("Cảnh báo", "Hãy chọn ít nhất 1 Chủ đề/Tuần!")

            selected_ids = []
            if mode == "topic":
                selected_ids = [int(item.split(" - ")[0]) for item in selected_items]
            else:
                selected_ids = [int(item.replace("Tuần ", "")) for item in selected_items]

            num_q = int(self.ent_num.get())
            ma_de = self.ent_code.get().zfill(3)

            import database
            questions = database.get_exercises_by_custom_filter(mode, selected_ids, diff_val, num_q)
            if not questions: 
                from tkinter import messagebox
                return messagebox.showerror("Lỗi", "Ngân hàng trống!")

            exam_body = r"\begin{enumerate}" + "\n"
            key_body = r"\begin{itemize}" + "\n"

            # ==============================================================
            # BỘ BIÊN DỊCH TOÁN HỌC CHO CÂU HỎI THẾ HỆ MỚI (@...@)
            # ==============================================================
            import sympy as sp
            import re
            safe_env = {
                'x': sp.Symbol('x'), 'n': sp.Symbol('n'), 'y': sp.Symbol('y'),
                'lim': sp.limit, 'limit': sp.limit, 'exp': sp.exp, 'sin': sp.sin, 'cos': sp.cos, 'tan': sp.tan,
                'asin': sp.asin, 'acos': sp.acos, 'atan': sp.atan, 'pi': sp.pi, 'oo': sp.oo, 'sp': sp,
                'abs': sp.Abs, 'sqrt': sp.sqrt, 'root': sp.root, 'integrate': sp.integrate, 'diff': sp.diff,
                'Sum': sp.Sum, 'simplify': sp.simplify, 'series': sp.series, 'ln': sp.log,
                'log': lambda val, base=10: sp.log(val, base)
            }

            def eval_template(template_str, params_dict):
                if not template_str: return ""
                def evaluate_match(match):
                    inner_code = match.group(1).strip()
                    for k, v in params_dict.items():
                        inner_code = re.sub(rf'\b{k}\b', str(v), inner_code)
                    try:
                        result = eval(inner_code, {"__builtins__": {}}, safe_env)
                        if isinstance(result, (sp.Basic, sp.MatrixBase)):
                            if "series" in inner_code: return sp.latex(result, ln_notation=True, order='rev-lex')
                            return sp.latex(result, ln_notation=True)
                        return str(result)
                    except: return str(inner_code)
                
                res = re.sub(r'@(.*?)@', evaluate_match, template_str)
                res = res.replace("asin", r"\arcsin").replace("acos", r"\arccos")
                def clean_log(m):
                    A = m.group(1).replace(r'\left(', '').replace(r'\right)', '').strip()
                    B = m.group(2).replace(r'\left(', '').replace(r'\right)', '').strip()
                    if A.startswith('(') and A.endswith(')'): A = A[1:-1]
                    if B.startswith('(') and B.endswith(')'): B = B[1:-1]
                    return rf'\log_{{{B}}}{{\left({A}\right)}}'
                res = re.sub(r'\\frac\{\\ln\s*\{(.*?)\}\}\{\\ln\s*\{(.*?)\}\}', clean_log, res)
                res = res.replace(r"\left(\left(", r"\left(").replace(r"\right)\right)", r"\right)")
                res = res.replace(r"((", r"(").replace(r"))", r")")
                res = re.sub(r'\^\{1\}', '', res)
                res = re.sub(r'\^1(?!\d)', '', res)
                return res
            # ==============================================================

            for i, q_data in enumerate(questions, 1):
                f_text, has_param, latex_template, q_type, options_json, logic = q_data
                
                # PHÂN BIỆT CÂU HỎI THẾ HỆ MỚI (JSON) HAY CŨ (Text)
                is_new_format = f_text.strip().startswith("[") or f_text.strip().startswith("{")
                
                q_text = ""
                params = {}
                expr = None 
                
                if is_new_format:
                    # --- 1. XỬ LÝ SINH ĐỀ BÀI CHO HỆ MỚI ---
                    import json, random
                    try:
                        var_data = json.loads(f_text)
                        for v in var_data:
                            name = v["name"]
                            if v["type"] == "range":
                                # FIX LỖI: Ép kiểu chuỗi (string) sang số nguyên (int)
                                start = int(v["range"][0])
                                end = int(v["range"][1])
                                step = int(v["range"][2])
                                params[name] = random.choice(range(start, end + 1, step))
                            elif v["type"] == "list":
                                val = random.choice(v["set"])
                                # Cố gắng ép kiểu sang số để nếu dùng Logic Rule (a > 5) sẽ không bị lỗi
                                try:
                                    if val.strip().lstrip('-').isdigit():
                                        val = int(val.strip())
                                except: pass
                                params[name] = val
                                
                        q_text = eval_template(latex_template, params)
                    except Exception as e:
                        q_text = rf"Lỗi đọc template mới: {e}"
                else:
                    # --- 2. XỬ LÝ SINH ĐỀ BÀI CHO HỆ CŨ ---
                    try:
                        expr = sp.sympify(f_text)
                        if has_param:
                            import random
                            expr = expr.subs('k', random.randint(2, 7)) 
                        latex_fx = sp.latex(expr)
                        if not latex_template or latex_template.strip() == "":
                            q_text = rf"Tính: ${latex_fx}$"
                        else:
                            q_text = latex_template.replace("{f_x}", latex_fx)
                    except Exception as e:
                        q_text = rf"Lỗi đọc template cũ: {e}"

                exam_body += rf"\item {q_text}" + "\n"

                ans_text = ""
                
                # ==============================================================
                # XỬ LÝ ĐÁP ÁN (BAO GỒM LOGIC, TRẮC NGHIỆM VÀ TỰ LUẬN)
                # ==============================================================
                if q_type and "Trắc nghiệm" in q_type and options_json:
                    import json, random
                    try:
                        opts = json.loads(options_json)
                        available_chars = ['A', 'B', 'C', 'D', 'E', 'F', 'G', 'H', 'I', 'K']
                        
                        if opts.get("is_logic_pool"):
                            # [LOẠI 1] TRẮC NGHIỆM LOGIC
                            pool = opts["ans_pool"]
                            logic_rule = opts["logic_rule"]
                            local_env = params.copy()
                            exec(logic_rule, {"__builtins__": {}}, local_env)
                            correct_ans = str(local_env.get("correct_ans", "Lỗi gán đáp án"))
                            
                            wrongs = [ans for ans in pool if ans != correct_ans]
                            random.shuffle(wrongs)
                            selected_wrongs = wrongs[:3] # Lấy tối đa 3 đáp án sai
                            
                            final_choices = [correct_ans] + selected_wrongs
                            random.shuffle(final_choices)
                            
                            exam_body += r"\begin{itemize}" + "\n"
                            correct_char = ""
                            for idx, val in enumerate(final_choices):
                                char = available_chars[idx]
                                exam_body += rf"\item[{char}.] {val}" + "\n"
                                if val == correct_ans: correct_char = char
                            exam_body += r"\end{itemize}" + "\n\vspace{10pt}\n"
                            ans_text = rf"\textbf{{Đáp án: {correct_char}}}"
                            
                        else:
                            # [LOẠI 2] TRẮC NGHIỆM THƯỜNG (Có hỗ trợ @...@ của hệ mới)
                            valid_chars = [c for c in available_chars if c in opts]
                            original_correct_str = opts.get("correct", "").replace(" ", "")
                            correct_keys = original_correct_str.split(",")
                            
                            raw_values = []
                            for k in valid_chars:
                                val = opts[k]
                                if is_new_format: val = eval_template(val, params)
                                raw_values.append((k, val))
                                
                            correct_values = [v for k, v in raw_values if k in correct_keys]
                            random.shuffle(raw_values)
                            
                            exam_body += r"\begin{itemize}" + "\n"
                            new_correct_keys = []
                            for idx, (old_k, val) in enumerate(raw_values):
                                char = available_chars[idx]
                                exam_body += rf"\item[{char}.] {val}" + "\n"
                                if val in correct_values: new_correct_keys.append(char)
                            exam_body += r"\end{itemize}" + "\n\vspace{10pt}\n"
                            
                            new_correct_str = ", ".join(sorted(new_correct_keys))
                            ans_text = rf"\textbf{{Đáp án: {new_correct_str}}}"
                            
                    except Exception as e: 
                        ans_text = rf"Lỗi xử lý đáp án: {e}"
                        
                else:
                    # [LOẠI 3] TỰ LUẬN
                    exam_body += r"\vspace{40pt}" + "\n"
                    if logic and logic.strip() and logic != "Để trống nếu muốn SymPy tự giải...":
                        ans_text = eval_template(logic, params) if is_new_format else logic
                    else:
                        if is_new_format:
                            ans_text = "Câu hỏi tự luận (GV tự chấm)."
                        else:
                            # Hệ cũ tự giải
                            try:
                                n = sp.symbols('n') 
                                lim = sp.limit(expr, n, sp.oo)
                                ans_text = rf"Giới hạn $\lim_{{n \to \infty}} u_n = {sp.latex(lim)}$"
                                if lim != 0: ans_text += r" $\neq 0 \Rightarrow$ \textbf{Chuỗi Phân kỳ}."
                                else:
                                    series_sum = sp.Sum(expr, (n, 1, sp.oo))
                                    is_conv = series_sum.is_convergent()
                                    if is_conv is True: ans_text += r" $\Rightarrow$ \textbf{Chuỗi Hội tụ}."
                                    elif is_conv is False: ans_text += r" $\Rightarrow$ \textbf{Chuỗi Phân kỳ}."
                                    else: ans_text += r" $\Rightarrow$ (Cần dùng tiêu chuẩn xét tiếp)."
                            except:
                                ans_text = "Câu hỏi tự luận (GV tự chấm)."

                key_body += rf"\item \textbf{{Câu {i}:}} {ans_text}" + "\n\n"

            exam_body += r"\end{enumerate}"
            key_body += r"\end{itemize}"

            title_mode = "CHỦ ĐỀ" if mode == "topic" else "TUẦN"
            title_ids = ", ".join(map(str, selected_ids))
            diff_str = "" if diff_val == "Tất cả" else f" - ĐỘ KHÓ: {diff_val.split(' - ')[1].upper()}"
            
            title_de = f"ĐỀ ÔN TẬP: {title_mode} {title_ids}{diff_str}"
            title_da = f"HƯỚNG DẪN CHẤM (MÃ ĐỀ {ma_de})"
            
            self.export_pdf(self.path_de.get(), f"De_On_Tap_Ma_{ma_de}", exam_body, title_de)
            self.export_pdf(self.path_de.get(), f"Dap_An_Ma_{ma_de}", key_body, title_da)
            
            from tkinter import messagebox
            messagebox.showinfo("Xong!", f"Đã xuất file De_On_Tap_Ma_{ma_de}.pdf và Dap_An_Ma_{ma_de}.pdf")

        except Exception as e:
            from tkinter import messagebox
            messagebox.showerror("Lỗi Thuật Toán", f"Có lỗi xảy ra: {e}")
            
    def setup_editor_tab(self):
        # Triệu hồi toàn bộ giao diện từ file template_builder.py và nhúng vào tab_edit
        self.builder_ui = TemplateBuilderIDE(self.tab_edit)
        self.builder_ui.pack(fill="both", expand=True)

    def toggle_options_frame(self, choice):
        """Hiện khung Trắc nghiệm hoặc Khung Lời giải tùy theo Loại câu hỏi"""
        if "Trắc nghiệm" in choice:
            self.solution_frame.pack_forget()
            self.opts_frame.pack(fill="x")
        else:
            self.opts_frame.pack_forget()
            self.solution_frame.pack(fill="x")
    def render_latex_to_image(self, latex_str, text_color):
        fig = plt.figure(figsize=(4, 1.2), dpi=100)
        fig.patch.set_alpha(0.0) 
        fig.text(0.5, 0.5, f"${latex_str}$", size=18, ha='center', va='center', math_fontfamily='cm', color=text_color)
        
        buf = io.BytesIO()
        plt.savefig(buf, format='png', bbox_inches='tight', pad_inches=0.1, transparent=True)
        plt.close(fig)
        buf.seek(0)
        return Image.open(buf)

    def update_preview(self, *args):
        f_text = self.func_var.get().strip()
        if not f_text:
            self.lbl_preview.configure(image="", text="Gõ hàm số để xem trước...")
            return

        try:
            # Đã bỏ evaluate=False để SymPy chuẩn hóa phân số gọn gàng
            expr = sp.sympify(f_text)
            latex_str = sp.latex(expr)
            
            img_black = self.render_latex_to_image(latex_str, "black")
            img_white = self.render_latex_to_image(latex_str, "white")
            
            ctk_img = ctk.CTkImage(light_image=img_black, dark_image=img_white, size=(img_black.width, img_black.height))
            self.lbl_preview.configure(image=ctk_img, text="")
        except Exception:
            self.lbl_preview.configure(image="", text="Đang gõ cú pháp...")

    def save_to_db(self):
        try:
            week = self.cb_week.get().replace("Tuần ", "")
            topic = self.cb_topic.get()
            diff = self.cb_diff.get()
            func_text = self.txt_function.get().strip() 
            has_param = 1 if self.chk_param.get() else 0
            latex_template = self.txt_latex.get("0.0", "end").strip()
            q_type = self.cb_qtype.get()

            # Lấy Lời giải tự luận
            solution_logic = ""
            if "Tự luận" in q_type:
                solution_text = self.txt_solution.get("0.0", "end").strip()
                if solution_text and solution_text != "Để trống nếu muốn SymPy tự giải...":
                    solution_logic = solution_text

            # Lấy Đáp án trắc nghiệm
            options_json = ""
            if "Trắc nghiệm" in q_type:
                opts = {}
                for char, ent in self.opt_entries.items():
                    val = ent.get().strip()
                    if val: 
                        opts[char] = val
                opts["correct"] = self.ent_correct.get().strip()
                import json
                options_json = json.dumps(opts, ensure_ascii=False)

            week_id = int(week)
            topic_id = int(topic.split(" - ")[0])
            import database 
            database.add_exercise(week_id, topic_id, diff, func_text, has_param, latex_template, q_type, options_json, solution_logic)
            
            from tkinter import messagebox
            messagebox.showinfo("Thành công", "Đã lưu câu hỏi vào CSDL!")
        except Exception as e:
            from tkinter import messagebox
            messagebox.showerror("Lỗi Lưu CSDL", f"Có lỗi xảy ra: {e}")

    def auto_generate_function(self):
        """Gọi Engine Toán học để sinh hàm tự động dựa trên cấu hình đang chọn"""
        try:
            # Lấy thông tin hiện tại
            topic_str = self.cb_topic.get()
            topic_id = int(topic_str.split(" - ")[0])
            diff_str = self.cb_diff.get()
            difficulty = int(diff_str.split(" - ")[0])

            # Gọi Nhà máy sinh hàm
            expr, latex_str = math_engine.generate_random_function(topic_id, difficulty)

            # Xóa ô cũ, điền hàm mới dạng chuỗi vào TextBox
            self.ent_func.delete(0, 'end')
            self.ent_func.insert(0, str(expr))
            
            # Tự động gán tick "Có tham số k" nếu hàm sinh ra có chứa biến k
            if 'k' in str(expr):
                self.chk_param_var.set(True)
            else:
                self.chk_param_var.set(False)

            # Khung Preview sẽ tự động render do đã được bind sự kiện
        except Exception as e:
            messagebox.showerror("Lỗi Logic", f"Lỗi khi sinh hàm tự động: {e}")
    
    # --- HÀM XỬ LÝ ĐƯỜNG DẪN & XUẤT PDF ---
    def set_path(self, mode):
        p = filedialog.askdirectory()
        if p:
            if mode == 'de': self.path_de.set(p)
            else: self.path_da.set(p)
            save_config('Paths', mode, p)

    def export_pdf(self, folder, fname, content, title):
        prev_dir = os.getcwd()
        try:
            os.chdir(folder)
            tex_file = f"{fname}.tex"
            
            latex_template = r"""\documentclass[12pt]{article}
\usepackage[utf8]{inputenc}
\usepackage[utf8]{vietnam}
\usepackage{amsmath, amssymb, geometry}
\geometry{margin=1in}

\begin{document}
\begin{center} 
    \Large \textbf{""" + title + r"""} 
\end{center}
\vspace{10pt}
""" + content + r"""
\end{document}
"""
            with open(tex_file, "w", encoding="utf-8") as f:
                f.write(latex_template)
            
            result = subprocess.run(
                ["pdflatex", "-interaction=nonstopmode", tex_file], 
                stdout=subprocess.DEVNULL, 
                stderr=subprocess.DEVNULL
            )
            
            for ext in [".tex", ".aux", ".log"]:
                temp_file = fname + ext
                if os.path.exists(temp_file):
                    os.remove(temp_file)
            
        except Exception as e:
            print(f"Lỗi tại export_pdf: {e}")
        finally:
            os.chdir(prev_dir)

if __name__ == "__main__":
    app = HustMathApp()
    app.mainloop()