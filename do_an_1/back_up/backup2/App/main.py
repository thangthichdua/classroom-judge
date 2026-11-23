import sympy as sp
import os
import subprocess
import customtkinter as ctk
from tkinter import filedialog, messagebox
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
        """Mở cửa sổ Popup để chỉnh sửa câu hỏi (Hỗ trợ cả Trắc nghiệm)"""
        selected_item = self.tree.selection()
        if not selected_item: return messagebox.showwarning("Cảnh báo", "Hãy click chọn một câu hỏi!")
        if len(selected_item) > 1: return messagebox.showwarning("Cảnh báo", "Chỉ có thể chỉnh sửa 1 câu!")

        ex_id = self.tree.item(selected_item[0], "values")[0]
        row = database.get_exercise_by_id(ex_id)
        if not row: return messagebox.showerror("Lỗi", "Không tìm thấy dữ liệu!")
        
        # Lấy đủ 7 trường dữ liệu từ DB
        old_week, old_topic, old_diff, old_latex, old_qtype, old_opts_json, old_logic = row

        edit_win = ctk.CTkToplevel(self)
        edit_win.title(f"Chỉnh sửa Câu hỏi ID: {ex_id}")
        edit_win.geometry("600x500")
        edit_win.attributes('-topmost', True)

        form_frame = ctk.CTkFrame(edit_win)
        form_frame.pack(fill="both", expand=True, padx=20, pady=10)

        # 1. Tuần, Chủ đề, Độ khó
        ctk.CTkLabel(form_frame, text="Tuần:").grid(row=0, column=0, padx=5, pady=10, sticky="e")
        cb_week = ctk.CTkComboBox(form_frame, values=[str(i) for i in range(1, 16)], width=70)
        cb_week.set(str(old_week))
        cb_week.grid(row=0, column=1, padx=5, pady=10, sticky="w")

        ctk.CTkLabel(form_frame, text="Độ khó:").grid(row=0, column=2, padx=5, pady=10, sticky="e")
        diff_list = ["1 - Dễ", "2 - Trung bình", "3 - Khó"]
        cb_diff = ctk.CTkComboBox(form_frame, values=diff_list, width=120)
        cb_diff.set(diff_list[old_diff - 1])
        cb_diff.grid(row=0, column=3, padx=5, pady=10, sticky="w")

        ctk.CTkLabel(form_frame, text="Chủ đề:").grid(row=1, column=0, padx=5, pady=10, sticky="e")
        topic_str = [t for t in self.topic_list if t.startswith(str(old_topic) + " - ")][0]
        cb_topic = ctk.CTkComboBox(form_frame, values=self.topic_list, width=350)
        cb_topic.set(topic_str)
        cb_topic.grid(row=1, column=1, columnspan=3, padx=5, pady=10, sticky="w")

        # 2. Loại câu hỏi & Mẫu LaTeX
        ctk.CTkLabel(form_frame, text="Loại câu:").grid(row=2, column=0, padx=5, pady=10, sticky="e")
        cb_qtype = ctk.CTkComboBox(form_frame, values=["Tự luận", "Trắc nghiệm 1 ĐÁ", "Trắc nghiệm Nhiều ĐÁ", "Lý thuyết"], width=150)
        cb_qtype.set(old_qtype if old_qtype else "Tự luận")
        cb_qtype.grid(row=2, column=1, columnspan=3, padx=5, pady=10, sticky="w")

        ctk.CTkLabel(form_frame, text="LaTeX:").grid(row=3, column=0, padx=5, pady=10, sticky="ne")
        txt_latex = ctk.CTkTextbox(form_frame, width=350, height=80)
        txt_latex.grid(row=3, column=1, columnspan=3, padx=5, pady=10, sticky="w")
        txt_latex.insert("0.0", old_latex)

        # 3. Khung sửa Đáp án (Chỉ hiện khi là Trắc nghiệm)
        opts_frame = ctk.CTkFrame(form_frame, fg_color="transparent")
        opts_frame.grid(row=4, column=1, columnspan=3, pady=5, sticky="w")
        
        entries = {}
        for i, opt in enumerate(["A", "B", "C", "D"]):
            ctk.CTkLabel(opts_frame, text=f"{opt}:").grid(row=0, column=i*2, padx=2)
            ent = ctk.CTkEntry(opts_frame, width=70)
            ent.grid(row=0, column=i*2+1, padx=2)
            entries[opt] = ent

        # THÊM Ô CHỌN ĐÁP ÁN ĐÚNG TRONG POPUP
        ctk.CTkLabel(opts_frame, text="Đúng:").grid(row=0, column=8, padx=(10, 2))
        cb_correct_edit = ctk.CTkComboBox(opts_frame, values=["A", "B", "C", "D"], width=60)
        cb_correct_edit.grid(row=0, column=9, padx=2)

        # Giải mã JSON cũ đổ vào các ô A, B, C, D và Đáp án đúng
        import json
        if old_opts_json:
            try:
                opts_dict = json.loads(old_opts_json)
                for opt in ["A", "B", "C", "D"]:
                    if opt in opts_dict: entries[opt].insert(0, opts_dict[opt])
                # Gán lại giá trị cho ô chọn Đáp án đúng
                if "correct" in opts_dict:
                    cb_correct_edit.set(opts_dict["correct"])
            except: pass

        def save_edit():
            new_week = int(cb_week.get())
            new_topic = int(cb_topic.get().split(" - ")[0])
            new_diff = int(cb_diff.get().split(" - ")[0])
            new_latex = txt_latex.get("0.0", "end").strip()
            new_qtype = cb_qtype.get()
            
            new_opts_json = ""
            if "Trắc nghiệm" in new_qtype:
                new_opts_dict = {opt: entries[opt].get() for opt in ["A", "B", "C", "D"]}
                new_opts_dict["correct"] = cb_correct_edit.get() # <--- Lưu lại khi sửa
                new_opts_json = json.dumps(new_opts_dict, ensure_ascii=False)

            try:
                database.update_exercise(ex_id, new_week, new_topic, new_diff, new_latex, new_qtype, new_opts_json, old_logic)
                messagebox.showinfo("Thành công", "Đã cập nhật câu hỏi!", parent=edit_win)
                edit_win.destroy()
                self.load_db_data()
            except Exception as e:
                messagebox.showerror("Lỗi", f"Lỗi CSDL: {e}", parent=edit_win)

        ctk.CTkButton(edit_win, text="Lưu thay đổi", fg_color="#27AE60", hover_color="#2ECC71", command=save_edit).pack(pady=10)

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
                return messagebox.showwarning("Cảnh báo", f"Hãy tích chọn ít nhất 1 {'Chủ đề' if mode == 'topic' else 'Tuần'}!")

            selected_ids = []
            if mode == "topic":
                selected_ids = [int(item.split(" - ")[0]) for item in selected_items]
            else:
                selected_ids = [int(item.replace("Tuần ", "")) for item in selected_items]

            num_q = int(self.ent_num.get())
            ma_de = self.ent_code.get().zfill(3)

            questions = database.get_exercises_by_custom_filter(mode, selected_ids, diff_val, num_q)
            if not questions: return messagebox.showerror("Lỗi", "Ngân hàng trống!")

            # --- KHỞI TẠO 2 BẢN LƯU (ĐỀ THI & ĐÁP ÁN) ---
            exam_body = r"\begin{enumerate}" + "\n"
            key_body = r"\begin{itemize}" + "\n"

            for i, q_data in enumerate(questions, 1):
                f_text, has_param, latex_template, q_type, options_json, logic = q_data
                
                # 1. Thay số bằng SymPy
                import sympy as sp
                expr = sp.sympify(f_text)
                if has_param:
                    import random
                    k_val = random.randint(2, 7)
                    expr = expr.subs('k', k_val) 

                latex_fx = sp.latex(expr)
                
                # SỬA LỖI TÀNG HÌNH: Nếu quên nhập mẫu LaTeX thì dùng câu mặc định
                if not latex_template or latex_template.strip() == "":
                    q_text = rf"Tính/Xét sự hội tụ: ${latex_fx}$"
                else:
                    q_text = latex_template.replace("{f_x}", latex_fx)
                
                exam_body += rf"\item {q_text}" + "\n"

                # 2. XỬ LÝ ĐÁP ÁN VÀ TRẮC NGHIỆM
                ans_text = ""
                
                if q_type and "Trắc nghiệm" in q_type and options_json:
                    import json
                    try:
                        opts = json.loads(options_json)
                        # Đã bỏ dấu $ ở các đáp án A, B, C, D để không bị dính chữ tiếng Việt
                        exam_body += r"\begin{itemize}" + "\n"
                        exam_body += rf"\item[A.] {opts.get('A', '')}" + "\n"
                        exam_body += rf"\item[B.] {opts.get('B', '')}" + "\n"
                        exam_body += rf"\item[C.] {opts.get('C', '')}" + "\n"
                        exam_body += rf"\item[D.] {opts.get('D', '')}" + "\n"
                        exam_body += r"\end{itemize}" + "\n"
                        
                        # Đã sửa lỗi space10pt bằng chuỗi thô r""
                        exam_body += r"\vspace{10pt}" + "\n" 
                        
                        correct_opt = opts.get("correct", "Chưa nhập")
                        ans_text = rf"\textbf{{Đáp án {correct_opt}}}"
                    except: pass
                else:
                    exam_body += r"\vspace{40pt}" + "\n"
                    try:
                        # Khai báo n là số nguyên dương để SymPy tính toán chuỗi chuẩn hơn
                        n = sp.symbols('n', integer=True, positive=True)
                        
                        # 1. Tính thử giới hạn trước (Điều kiện cần)
                        lim = sp.limit(expr, n, sp.oo)
                        ans_text = rf"Giới hạn $\lim_{{n \to \infty}} u_n = {sp.latex(lim)}$"
                        
                        if lim != 0: 
                            # Nếu khác 0 -> Kết luận luôn là Phân kỳ
                            ans_text += r" $\neq 0 \Rightarrow$ \textbf{Chuỗi Phân kỳ}."
                        else:
                            # 2. Nếu bằng 0 -> Kích hoạt "Siêu thuật toán" xét hội tụ của SymPy
                            series_sum = sp.Sum(expr, (n, 1, sp.oo))
                            is_conv = series_sum.is_convergent()
                            
                            if is_conv is True:
                                ans_text += r" $\Rightarrow$ \textbf{Chuỗi Hội tụ}."
                            elif is_conv is False:
                                ans_text += r" $\Rightarrow$ \textbf{Chuỗi Phân kỳ}."
                            else:
                                # Đề phòng SymPy gặp hàm quá phức tạp không giải được
                                ans_text += r" $\Rightarrow$ (Cần dùng tiêu chuẩn D'Alembert/Cauchy để tự xét tiếp)."
                    except:
                        ans_text = "Câu hỏi tự luận (GV tự xem xét chi tiết)."

                key_body += rf"\item \textbf{{Câu {i}:}} {ans_text}" + "\n\n"

            exam_body += r"\end{enumerate}"
            key_body += r"\end{itemize}"

            # 3. XUẤT 2 FILE PDF SONG SONG
            title_mode = "CHỦ ĐỀ" if mode == "topic" else "TUẦN"
            title_ids = ", ".join(map(str, selected_ids))
            diff_str = "" if diff_val == "Tất cả" else f" - ĐỘ KHÓ: {diff_val.split(' - ')[1].upper()}"
            
            title_de = f"ĐỀ ÔN TẬP: {title_mode} {title_ids}{diff_str}"
            title_da = f"HƯỚNG DẪN CHẤM (MÃ ĐỀ {ma_de})"
            
            self.export_pdf(self.path_de.get(), f"De_On_Tap_Ma_{ma_de}", exam_body, title_de)
            self.export_pdf(self.path_de.get(), f"Dap_An_Ma_{ma_de}", key_body, title_da)
            
            messagebox.showinfo("Thành công Kép!", f"Đã xuất thành công 2 file:\n1. De_On_Tap_Ma_{ma_de}.pdf\n2. Dap_An_Ma_{ma_de}.pdf")

        except Exception as e:
            messagebox.showerror("Lỗi Thuật Toán", f"Có lỗi xảy ra: {e}")
            
    def setup_editor_tab(self):
        """Tab 2: Trình soạn thảo với Bàn phím ảo & Hỗ trợ Trắc nghiệm/Tự luận"""
        ctk.CTkLabel(self.tab_edit, text="THÊM BÀI TẬP VÀO NGÂN HÀNG", font=("Arial", 20, "bold")).pack(pady=10)

        top_frame = ctk.CTkFrame(self.tab_edit, fg_color="transparent")
        top_frame.pack(fill="x", padx=20, pady=5)

        self.func_var = ctk.StringVar()
        self.func_var.trace_add("write", self.update_preview)

        input_frame = ctk.CTkFrame(top_frame)
        input_frame.pack(side="left", fill="both", expand=True, padx=(0, 10))
        
        ctk.CTkLabel(input_frame, text="Hàm số f(x):").grid(row=0, column=0, padx=10, pady=10)
        self.ent_func = ctk.CTkEntry(input_frame, width=250, font=("Arial", 16), textvariable=self.func_var)
        self.ent_func.grid(row=0, column=1, padx=10, pady=10, sticky="w")
        self.ent_func.focus()

        self.chk_param_var = ctk.BooleanVar(value=False)
        ctk.CTkCheckBox(input_frame, text="Có tham số k ∈ ℤ", variable=self.chk_param_var).grid(row=1, column=1, padx=10, pady=(0, 10), sticky="w")

        preview_frame = ctk.CTkFrame(top_frame)
        preview_frame.pack(side="right", fill="both", expand=True)
        ctk.CTkLabel(preview_frame, text="Preview Công Thức:", text_color="gray").pack(pady=(5, 0))
        self.lbl_preview = ctk.CTkLabel(preview_frame, text="Gõ hàm số để xem trước...", font=("Arial", 14, "italic"), height=80)
        self.lbl_preview.pack(expand=True, fill="both", padx=10, pady=10)

        # Bàn phím ảo (Giữ nguyên)
        kbd_frame = ctk.CTkFrame(self.tab_edit, fg_color="transparent")
        kbd_frame.pack(fill="x", padx=20, pady=5)
        keys = [
            [("x", "x"), ("y", "y"), ("k", "k"), ("x²", "**2"), ("xⁿ", "**"), ("7", "7"), ("8", "8"), ("9", "9"), ("/", "/")],
            [("t", "t"), ("!", "factorial("), ("n", "n"), ("√", "sqrt("), ("exp", "exp("), ("4", "4"), ("5", "5"), ("6", "6"), ("*", "*")],
            [("sin", "sin("), ("cos", "cos("), ("tan", "tan("), ("ln", "log("), ("|x|", "Abs("), ("1", "1"), ("2", "2"), ("3", "3"), ("-", "-")],
            [("arcsin", "asin("), ("arccos", "acos("), ("arctan", "atan("), ("π", "pi"), ("e", "E"), ("0", "0"), (".", "."), ("+", "+"), ("=", "=")],
            [("⌫ Xóa", "BACKSPACE"), ("C Xóa hết", "CLEAR")]
        ]
        for r, row in enumerate(keys):
            for c, (label, val) in enumerate(row):
                btn_color = "#E0E0E0" if label.isdigit() or label == "." else "#F5F5F5"
                text_color = "black"
                width = 50
                if label in ["⌫ Xóa", "C Xóa hết"]:
                    btn_color, text_color, width = "#E74C3C", "white", 100
                elif label in ["+", "-", "*", "/", "="]:
                    btn_color, text_color = "#3498DB", "white"
                btn = ctk.CTkButton(kbd_frame, text=label, width=width, height=40, fg_color=btn_color, text_color=text_color, hover_color="#BDC3C7", font=("Arial", 13, "bold"), command=lambda v=val: self.insert_math(v))
                if label in ["⌫ Xóa", "C Xóa hết"]: btn.grid(row=r, column=c*4, columnspan=4, padx=5, pady=3, sticky="we")
                else: btn.grid(row=r, column=c, padx=3, pady=3)

        # --- Meta data & Mẫu câu hỏi mới ---
        meta_frame = ctk.CTkFrame(self.tab_edit)
        meta_frame.pack(fill="both", expand=True, padx=20, pady=10)

        # Dòng 0: Tuần và Chủ đề
        ctk.CTkLabel(meta_frame, text="Tuần:").grid(row=0, column=0, padx=10, pady=10, sticky="e")
        self.cb_week = ctk.CTkComboBox(meta_frame, values=[str(i) for i in range(1, 16)], width=80)
        self.cb_week.grid(row=0, column=1, padx=10, pady=10, sticky="w")

        ctk.CTkLabel(meta_frame, text="Chủ đề:").grid(row=0, column=2, padx=10, pady=10, sticky="e")
        self.cb_topic = ctk.CTkComboBox(meta_frame, values=self.topic_list, width=350)
        self.cb_topic.grid(row=0, column=3, columnspan=2, padx=10, pady=10, sticky="w")

        # Dòng 1: Độ khó, Loại câu hỏi, VÀ Nút Sinh hàm (Gom chung 1 dòng)
        ctk.CTkLabel(meta_frame, text="Độ khó:").grid(row=1, column=0, padx=10, pady=10, sticky="e")
        self.cb_diff = ctk.CTkComboBox(meta_frame, values=["1 - Dễ", "2 - Trung bình", "3 - Khó"], width=150)
        self.cb_diff.grid(row=1, column=1, padx=10, pady=10, sticky="w")

        ctk.CTkLabel(meta_frame, text="Loại câu hỏi:").grid(row=1, column=2, padx=10, pady=10, sticky="e")
        self.cb_qtype = ctk.CTkComboBox(meta_frame, values=["Tự luận", "Trắc nghiệm 1 ĐÁ", "Trắc nghiệm Nhiều ĐÁ", "Lý thuyết"], command=self.toggle_options_frame)
        self.cb_qtype.grid(row=1, column=3, padx=10, pady=10, sticky="w")

        # Đặt nút Sinh hàm ở cột thứ 4 của Dòng 1
        btn_auto_gen = ctk.CTkButton(meta_frame, text="🎲 Tự động sinh hàm f(x)", width=160,
                                     fg_color="#8E44AD", hover_color="#9B59B6", 
                                     command=self.auto_generate_function)
        btn_auto_gen.grid(row=1, column=4, padx=10, pady=10, sticky="w")

        # Dòng 2: Mẫu LaTeX (Được đẩy xuống row 2)
        ctk.CTkLabel(meta_frame, text="Mẫu câu hỏi (LaTeX):").grid(row=2, column=0, padx=10, pady=10, sticky="ne")
        self.txt_latex = ctk.CTkTextbox(meta_frame, width=500, height=60)
        self.txt_latex.grid(row=2, column=1, columnspan=4, padx=10, pady=10, sticky="w")
        self.txt_latex.insert("0.0", r"VD: Giải phương trình: $y' + y = {f_x}$")

        # Dòng 3 (Ẩn/Hiện): Khung nhập đáp án Trắc nghiệm (Đẩy xuống row 3)
        self.opts_frame = ctk.CTkFrame(meta_frame, fg_color="transparent")
        
        ctk.CTkLabel(self.opts_frame, text="A:").grid(row=0, column=0, padx=2)
        self.ent_optA = ctk.CTkEntry(self.opts_frame, width=90)
        self.ent_optA.grid(row=0, column=1, padx=2)
        
        ctk.CTkLabel(self.opts_frame, text="B:").grid(row=0, column=2, padx=2)
        self.ent_optB = ctk.CTkEntry(self.opts_frame, width=90)
        self.ent_optB.grid(row=0, column=3, padx=2)
        
        ctk.CTkLabel(self.opts_frame, text="C:").grid(row=0, column=4, padx=2)
        self.ent_optC = ctk.CTkEntry(self.opts_frame, width=90)
        self.ent_optC.grid(row=0, column=5, padx=2)
        
        ctk.CTkLabel(self.opts_frame, text="D:").grid(row=0, column=6, padx=2)
        self.ent_optD = ctk.CTkEntry(self.opts_frame, width=90)
        self.ent_optD.grid(row=0, column=7, padx=2)

        ctk.CTkLabel(self.opts_frame, text="Đáp án ĐÚNG:").grid(row=0, column=8, padx=(15, 5))
        self.cb_correct_opt = ctk.CTkComboBox(self.opts_frame, values=["A", "B", "C", "D"], width=60)
        self.cb_correct_opt.grid(row=0, column=9, padx=2)

        # Cập nhật hàm toggle để hiển thị đúng row=3
        # (Lưu ý: Dòng này đã được tích hợp vào hàm toggle_options_frame bên dưới)

        btn_frame = ctk.CTkFrame(self.tab_edit, fg_color="transparent")
        btn_frame.pack(fill="x", padx=20, pady=5)
        ctk.CTkButton(btn_frame, text="Lưu vào CSDL", fg_color="#27AE60", hover_color="#2ECC71", command=self.save_to_db).pack(side="right", padx=10)

    def insert_math(self, val):
        if val == "CLEAR":
            self.ent_func.delete(0, 'end')
        elif val == "BACKSPACE":
            pos = self.ent_func.index("insert")
            if pos > 0:
                self.ent_func.delete(pos - 1, pos)
        else:
            pos = self.ent_func.index("insert")
            self.ent_func.insert(pos, val)
        self.ent_func.focus()

    def toggle_options_frame(self, choice):
        """Hiện khung A, B, C, D nếu chọn Trắc nghiệm"""
        if "Trắc nghiệm" in choice:
            self.opts_frame.grid(row=3, column=1, columnspan=4, pady=5, sticky="w") # Đổi thành row=3, columnspan=4
        else:
            self.opts_frame.grid_forget()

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
        f_text = self.ent_func.get().strip()
        if not f_text: return messagebox.showerror("Lỗi", "Vui lòng nhập hàm số f(x)!")

        has_param = 1 if self.chk_param_var.get() else 0
        week = int(self.cb_week.get())
        topic = int(self.cb_topic.get().split(" - ")[0])
        diff = int(self.cb_diff.get().split(" - ")[0])
        latex_temp = self.txt_latex.get("0.0", "end").strip()
        
        # Xử lý 3 trường dữ liệu mới
        q_type = self.cb_qtype.get()
        options_json = ""
        logic = "" # Dành cho Engine Giải toán ở Giai đoạn 3

        if "Trắc nghiệm" in q_type:
            import json
            opts_dict = {
                "A": self.ent_optA.get(),
                "B": self.ent_optB.get(),
                "C": self.ent_optC.get(),
                "D": self.ent_optD.get(),
                "correct": self.cb_correct_opt.get() # <--- Lưu thêm đáp án đúng
            }
            options_json = json.dumps(opts_dict, ensure_ascii=False)

        try:
            database.insert_exercise(week, topic, diff, f_text, has_param, latex_temp, q_type, options_json, logic)
            messagebox.showinfo("Thành công", f"Đã lưu câu hỏi ({q_type}) vào CSDL!")
            self.ent_func.delete(0, 'end')
            self.ent_optA.delete(0, 'end')
            self.ent_optB.delete(0, 'end')
            self.ent_optC.delete(0, 'end')
            self.ent_optD.delete(0, 'end')
        except Exception as e:
            messagebox.showerror("Lỗi CSDL", f"Lỗi lưu data: {e}")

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