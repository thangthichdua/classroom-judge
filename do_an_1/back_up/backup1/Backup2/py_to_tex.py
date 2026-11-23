import sympy as sp
import os
import subprocess
import customtkinter as ctk
from tkinter import filedialog, messagebox
import configparser
import database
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

        # --- THANH CÔNG CỤ (LỌC & SẮP XẾP) ---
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

        # --- KHUNG CHỨA BẢNG ---
        table_frame = ctk.CTkFrame(self.tab_db)
        table_frame.pack(fill="both", expand=True, padx=20, pady=5)

        # Ép kiểu màu cho Treeview (Dark Mode)
        style = ttk.Style()
        style.theme_use("default")
        style.configure("Treeview", background="#2b2b2b", foreground="white", rowheight=30, fieldbackground="#2b2b2b", borderwidth=0)
        style.map('Treeview', background=[('selected', '#1f538d')])
        style.configure("Treeview.Heading", background="#1f538d", foreground="white", font=('Arial', 11, 'bold'))

        # Khởi tạo bảng
        columns = ("id", "week", "topic", "diff", "func")
        self.tree = ttk.Treeview(table_frame, columns=columns, show="headings", height=15)
        
        self.tree.heading("id", text="ID")
        self.tree.heading("week", text="Tuần")
        self.tree.heading("topic", text="Chủ đề")
        self.tree.heading("diff", text="Độ khó")
        self.tree.heading("func", text="Hàm f(x)")
        
        # Căn chỉnh kích thước cột chống tràn màn hình
        self.tree.column("id", width=40, anchor="center")
        self.tree.column("week", width=50, anchor="center")
        self.tree.column("topic", width=70, anchor="center")
        self.tree.column("diff", width=100, anchor="center")
        self.tree.column("func", width=400, anchor="w")
        
        self.tree.pack(side="left", fill="both", expand=True)
        
        # Thanh cuộn
        scrollbar = ttk.Scrollbar(table_frame, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscroll=scrollbar.set)
        scrollbar.pack(side="right", fill="y")

        # Khung chứa các nút thao tác
        btn_frame = ctk.CTkFrame(self.tab_db, fg_color="transparent")
        btn_frame.pack(fill="x", padx=20, pady=10)
        
        ctk.CTkButton(btn_frame, text="Làm mới bảng", command=self.load_db_data).pack(side="left", padx=10)
        
        # Thêm nút Xóa (Bên phải cùng)
        ctk.CTkButton(btn_frame, text="Xóa câu đã chọn", fg_color="#E74C3C", hover_color="#C0392B", command=self.delete_selected).pack(side="right", padx=10)
        
        # Thêm nút Chỉnh sửa (Nằm cạnh nút Xóa)
        ctk.CTkButton(btn_frame, text="Chỉnh sửa câu đã chọn", fg_color="#3498DB", hover_color="#2980B9", command=self.edit_selected).pack(side="right", padx=10)
        # Tự động tải dữ liệu ban đầu
        self.after(500, self.load_db_data)

    def load_db_data(self):
        """Kéo dữ liệu từ SQLite (đã qua bộ lọc) đổ vào bảng"""
        for row in self.tree.get_children():
            self.tree.delete(row)
            
        try:
            # Lấy tham số từ thanh công cụ
            week_val = self.cb_filter_week.get()
            diff_val = self.cb_filter_diff.get()
            sort_val = self.cb_sort.get()

            # Gọi database với bộ lọc
            rows = database.get_filtered_exercises(week=week_val, diff=diff_val, sort_by=sort_val)
            
            if not rows:
                return # Bảng trống nếu lọc không ra kết quả

            # Từ điển map số sang chữ cho đẹp
            diff_map = {1: "Dễ", 2: "Trung bình", 3: "Khó"}

            # Đổ data vào bảng
            for r in rows:
                row_id, week, topic, diff, func = r
                topic_str = f"CĐ {topic}"
                diff_str = diff_map.get(diff, str(diff))
                
                self.tree.insert("", "end", values=(row_id, week, topic_str, diff_str, func))
                
        except Exception as e:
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
        """Mở cửa sổ Popup để chỉnh sửa câu hỏi"""
        selected_item = self.tree.selection()
        
        if not selected_item:
            return messagebox.showwarning("Cảnh báo", "Hãy click chọn một câu hỏi trong bảng để chỉnh sửa!")
        if len(selected_item) > 1:
            return messagebox.showwarning("Cảnh báo", "Chỉ có thể chỉnh sửa 1 câu hỏi cùng lúc!")

        # Lấy ID của câu hỏi đang chọn
        item = selected_item[0]
        ex_id = self.tree.item(item, "values")[0]

        # Rút dữ liệu chi tiết từ DB
        row = database.get_exercise_by_id(ex_id)
        if not row:
            return messagebox.showerror("Lỗi", "Không tìm thấy dữ liệu trong CSDL!")
        
        old_week, old_topic, old_diff, old_latex = row

        # --- TẠO CỬA SỔ POPUP ---
        edit_win = ctk.CTkToplevel(self)
        edit_win.title(f"Chỉnh sửa Câu hỏi ID: {ex_id}")
        edit_win.geometry("550x450")
        edit_win.attributes('-topmost', True) # Giữ popup luôn nổi lên trên cùng

        ctk.CTkLabel(edit_win, text="CẬP NHẬT THÔNG TIN", font=("Arial", 18, "bold")).pack(pady=15)

        form_frame = ctk.CTkFrame(edit_win)
        form_frame.pack(fill="both", expand=True, padx=20, pady=10)

        # 1. Khung sửa Tuần
        ctk.CTkLabel(form_frame, text="Tuần:").grid(row=0, column=0, padx=10, pady=10, sticky="e")
        cb_week = ctk.CTkComboBox(form_frame, values=[str(i) for i in range(1, 16)], width=80)
        cb_week.set(str(old_week)) # Gán giá trị cũ
        cb_week.grid(row=0, column=1, padx=10, pady=10, sticky="w")

        # 2. Khung sửa Chủ đề
        ctk.CTkLabel(form_frame, text="Chủ đề:").grid(row=1, column=0, padx=10, pady=10, sticky="e")
        # Tìm lại chuỗi Chủ đề dài dựa vào ID Chủ đề cũ
        topic_str = [t for t in self.topic_list if t.startswith(str(old_topic) + " - ")][0]
        cb_topic = ctk.CTkComboBox(form_frame, values=self.topic_list, width=350)
        cb_topic.set(topic_str) # Gán giá trị cũ
        cb_topic.grid(row=1, column=1, padx=10, pady=10, sticky="w")

        # 3. Khung sửa Độ khó
        ctk.CTkLabel(form_frame, text="Độ khó:").grid(row=2, column=0, padx=10, pady=10, sticky="e")
        diff_list = ["1 - Dễ", "2 - Trung bình", "3 - Khó"]
        cb_diff = ctk.CTkComboBox(form_frame, values=diff_list, width=150)
        cb_diff.set(diff_list[old_diff - 1]) # Gán giá trị cũ
        cb_diff.grid(row=2, column=1, padx=10, pady=10, sticky="w")

        # 4. Khung sửa Mẫu LaTeX
        ctk.CTkLabel(form_frame, text="Mẫu LaTeX:").grid(row=3, column=0, padx=10, pady=10, sticky="ne")
        txt_latex = ctk.CTkTextbox(form_frame, width=350, height=100)
        txt_latex.grid(row=3, column=1, padx=10, pady=10, sticky="w")
        txt_latex.insert("0.0", old_latex) # Gán mẫu LaTeX cũ vào Textbox

        # --- HÀM XỬ LÝ LƯU THAY ĐỔI ---
        def save_edit():
            new_week = int(cb_week.get())
            new_topic = int(cb_topic.get().split(" - ")[0])
            new_diff = int(cb_diff.get().split(" - ")[0])
            new_latex = txt_latex.get("0.0", "end").strip()

            if not new_latex:
                return messagebox.showwarning("Cảnh báo", "Mẫu LaTeX không được để trống!", parent=edit_win)

            try:
                # Gọi CSDL để update
                database.update_exercise(ex_id, new_week, new_topic, new_diff, new_latex)
                messagebox.showinfo("Thành công", "Đã cập nhật câu hỏi thành công!", parent=edit_win)
                edit_win.destroy()      # Đóng popup
                self.load_db_data()     # Tự động tải lại bảng để thấy kết quả mới
            except Exception as e:
                messagebox.showerror("Lỗi", f"Lỗi cập nhật CSDL: {e}", parent=edit_win)

        # Nút Lưu
        ctk.CTkButton(edit_win, text="Lưu thay đổi", fg_color="#27AE60", hover_color="#2ECC71", command=save_edit).pack(pady=15)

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
            diff_val = self.cb_gen_diff.get() # Lấy giá trị độ khó từ giao diện
            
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

            # Truyền thêm diff_val vào hàm database
            questions = database.get_exercises_by_custom_filter(mode, selected_ids, diff_val, num_q)
            
            if not questions:
                return messagebox.showerror("Lỗi", "Ngân hàng chưa có câu hỏi nào cho cấu hình bạn vừa chọn!")
            if len(questions) < num_q:
                messagebox.showwarning("Cảnh báo", f"Ngân hàng chỉ có {len(questions)} câu thỏa mãn. App sẽ xuất toàn bộ số câu đó!")

            exam_body = r"\begin{enumerate}" + "\n"

            for i, q_data in enumerate(questions, 1):
                f_text, has_param, latex_template = q_data
                expr = sp.sympify(f_text)

                if has_param:
                    import random
                    k_val = random.randint(2, 7)
                    expr = expr.subs('k', k_val) 

                latex_fx = sp.latex(expr)
                q_text = latex_template.replace("{f_x}", latex_fx)
                exam_body += rf"\item {q_text} \vspace{{40pt}}" + "\n"

            exam_body += r"\end{enumerate}"

            title_mode = "CHỦ ĐỀ" if mode == "topic" else "TUẦN"
            title_ids = ", ".join(map(str, selected_ids))
            diff_str = "" if diff_val == "Tất cả" else f" - ĐỘ KHÓ: {diff_val.split(' - ')[1].upper()}"
            title = f"ĐỀ ÔN TẬP: {title_mode} {title_ids}{diff_str}"
            
            self.export_pdf(self.path_de.get(), f"De_On_Tap_Ma_{ma_de}", exam_body, title)
            messagebox.showinfo("Xong!", f"Đã xuất thành công mã đề {ma_de}")

        except Exception as e:
            messagebox.showerror("Lỗi Thuật Toán", f"Có lỗi xảy ra: {e}")
            
    def setup_editor_tab(self):
        """Tab 2: Trình soạn thảo với Bàn phím ảo & Real-time Preview"""
        ctk.CTkLabel(self.tab_edit, text="THÊM BÀI TẬP VÀO NGÂN HÀNG", font=("Arial", 20, "bold")).pack(pady=10)

        # Khung chứa Nhập liệu và Preview
        top_frame = ctk.CTkFrame(self.tab_edit, fg_color="transparent")
        top_frame.pack(fill="x", padx=20, pady=5)

        # Biến StringVar để theo dõi thao tác gõ (Real-time trigger)
        self.func_var = ctk.StringVar()
        self.func_var.trace_add("write", self.update_preview)

        # Cột trái: Nhập liệu
        input_frame = ctk.CTkFrame(top_frame)
        input_frame.pack(side="left", fill="both", expand=True, padx=(0, 10))
        
        ctk.CTkLabel(input_frame, text="Hàm số f(x):").grid(row=0, column=0, padx=10, pady=10)
        self.ent_func = ctk.CTkEntry(input_frame, width=250, font=("Arial", 16), textvariable=self.func_var)
        self.ent_func.grid(row=0, column=1, padx=10, pady=10, sticky="w")
        self.ent_func.focus()

        self.chk_param_var = ctk.BooleanVar(value=False)
        ctk.CTkCheckBox(input_frame, text="Có tham số k ∈ ℤ", variable=self.chk_param_var).grid(row=1, column=1, padx=10, pady=(0, 10), sticky="w")

        # Cột phải: Real-time Preview
        preview_frame = ctk.CTkFrame(top_frame)
        preview_frame.pack(side="right", fill="both", expand=True)
        ctk.CTkLabel(preview_frame, text="Preview Công Thức:", text_color="gray").pack(pady=(5, 0))
        
        self.lbl_preview = ctk.CTkLabel(preview_frame, text="Gõ hàm số để xem trước...", font=("Arial", 14, "italic"), height=80)
        self.lbl_preview.pack(expand=True, fill="both", padx=10, pady=10)

        # --- Bàn phím ảo ---
        kbd_frame = ctk.CTkFrame(self.tab_edit, fg_color="transparent")
        kbd_frame.pack(fill="x", padx=20, pady=5)

        keys = [
            [("x", "x"), ("y", "y"), ("k", "k"), ("x²", "**2"), ("xⁿ", "**"), ("7", "7"), ("8", "8"), ("9", "9"), ("/", "/")],
            # Giữ lại n, thay s bằng !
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
                    btn_color = "#E74C3C"
                    text_color = "white"
                    width = 100
                elif label in ["+", "-", "*", "/", "="]:
                    btn_color = "#3498DB"
                    text_color = "white"

                btn = ctk.CTkButton(
                    kbd_frame, text=label, width=width, height=40,
                    fg_color=btn_color, text_color=text_color, hover_color="#BDC3C7",
                    font=("Arial", 13, "bold"),
                    command=lambda v=val: self.insert_math(v)
                )
                
                if label in ["⌫ Xóa", "C Xóa hết"]:
                    btn.grid(row=r, column=c*4, columnspan=4, padx=5, pady=3, sticky="we")
                else:
                    btn.grid(row=r, column=c, padx=3, pady=3)

        # --- Meta data (Tuần, Chủ đề, v.v.) ---
        meta_frame = ctk.CTkFrame(self.tab_edit)
        meta_frame.pack(fill="both", expand=True, padx=20, pady=10)

        self.topic_list = [
            "1 - Đại cương về chuỗi số",
            "2 - Chuỗi số dương",
            "3 - Chuỗi số có số hạng có dấu bất kỳ",
            "4 - Chuỗi luỹ thừa",
            "5 - Chuỗi Fourier",
            "6 - PTVP cấp một",
            "7 - PTVP cấp hai (đến hết PTVPTT thuần nhất)",
            "8 - PTVPTT cấp 2 không thuần nhất và Hệ PTVP cấp 1",
            "9 - Biến đổi Laplace, BĐ Laplace của đạo hàm và tích phân",
            "10 - Phép tịnh tiến, đạo hàm và tích phân của phép BĐ"
        ]

        ctk.CTkLabel(meta_frame, text="Tuần (1-15):").grid(row=0, column=0, padx=10, pady=10, sticky="e")
        self.cb_week = ctk.CTkComboBox(meta_frame, values=[str(i) for i in range(1, 16)], width=80)
        self.cb_week.grid(row=0, column=1, padx=10, pady=10, sticky="w")

        ctk.CTkLabel(meta_frame, text="Chủ đề:").grid(row=0, column=2, padx=10, pady=10, sticky="e")
        self.cb_topic = ctk.CTkComboBox(meta_frame, values=self.topic_list, width=350)
        self.cb_topic.grid(row=0, column=3, padx=10, pady=10, sticky="w")

        ctk.CTkLabel(meta_frame, text="Độ khó:").grid(row=1, column=0, padx=10, pady=10, sticky="e")
        self.cb_diff = ctk.CTkComboBox(meta_frame, values=["1 - Dễ", "2 - Trung bình", "3 - Khó"], width=150)
        self.cb_diff.grid(row=1, column=1, columnspan=3, padx=10, pady=10, sticky="w")

        ctk.CTkLabel(meta_frame, text="Mẫu LaTeX:\n(Dùng {biến} để đục lỗ)").grid(row=2, column=0, padx=10, pady=10, sticky="ne")
        self.txt_latex = ctk.CTkTextbox(meta_frame, width=450, height=80)
        self.txt_latex.grid(row=2, column=1, columnspan=3, padx=10, pady=10)
        self.txt_latex.insert("0.0", r"VD: Giải phương trình vi phân sau: $y' + y = {f_x}$")

        # Nút lưu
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
        if not f_text:
            return messagebox.showerror("Lỗi", "Vui lòng nhập hàm số f(x)!")

        has_param = 1 if self.chk_param_var.get() else 0
        week = int(self.cb_week.get())
        topic = int(self.cb_topic.get().split(" - ")[0])
        diff = int(self.cb_diff.get().split(" - ")[0])
        latex_temp = self.txt_latex.get("0.0", "end").strip()

        try:
            database.insert_exercise(week, topic, diff, f_text, has_param, latex_temp)
            messagebox.showinfo("Thành công", f"Đã lưu hàm {f_text} vào CSDL!")
            self.ent_func.delete(0, 'end')
        except Exception as e:
            messagebox.showerror("Lỗi CSDL", f"Lỗi lưu data: {e}")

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