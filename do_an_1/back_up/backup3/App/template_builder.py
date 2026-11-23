import customtkinter as ctk
import random
import re
import sympy as sp
import matplotlib.pyplot as plt
from PIL import Image
import io
import json

class TemplateBuilderIDE(ctk.CTkFrame):
    def __init__(self, master):
        super().__init__(master, fg_color="transparent")
        
        self.vars_list = [] 
        self.setup_ui()

    def setup_ui(self):
        self.main_scroll = ctk.CTkScrollableFrame(self, fg_color="transparent")
        self.main_scroll.pack(fill="both", expand=True, padx=20, pady=10)

        # ==========================================
        # METADATA (XẾP DỌC CHỐNG TRÀN MÀN HÌNH)
        # ==========================================
        frame_meta = ctk.CTkFrame(self.main_scroll)
        frame_meta.pack(fill="x", pady=(0, 10), ipadx=10, ipady=10)
        
        frame_meta.columnconfigure(1, weight=1) # Cột 2 tự động giãn

        ctk.CTkLabel(frame_meta, text="Tuần:").grid(row=0, column=0, sticky="w", padx=10, pady=5)
        self.cb_week = ctk.CTkComboBox(frame_meta, values=[str(i) for i in range(1, 16)])
        self.cb_week.grid(row=0, column=1, sticky="ew", padx=10, pady=5)

        ctk.CTkLabel(frame_meta, text="Chủ đề:").grid(row=1, column=0, sticky="w", padx=10, pady=5)
        self.cb_topic = ctk.CTkComboBox(frame_meta, values=["1 - Đại cương về chuỗi số", "2 - Chuỗi số dương", "3 - Chuỗi có dấu tùy ý", "7 - Chuỗi lũy thừa", "9 - Khai triển Maclaurin/Taylor", "11 - Chuỗi Fourier"])
        self.cb_topic.grid(row=1, column=1, sticky="ew", padx=10, pady=5)

        ctk.CTkLabel(frame_meta, text="Độ khó:").grid(row=2, column=0, sticky="w", padx=10, pady=5)
        self.cb_diff = ctk.CTkComboBox(frame_meta, values=["1 - Dễ", "2 - Trung bình", "3 - Khó"])
        self.cb_diff.grid(row=2, column=1, sticky="ew", padx=10, pady=5)

        ctk.CTkLabel(frame_meta, text="Loại câu hỏi:").grid(row=3, column=0, sticky="w", padx=10, pady=5)
        self.cb_qtype = ctk.CTkComboBox(frame_meta, values=["Tự luận", "Trắc nghiệm 1 ĐÁ", "Trắc nghiệm Nhiều ĐÁ", "Trắc nghiệm Logic"], width=180, command=self.toggle_options_frame)        
        self.cb_qtype.grid(row=3, column=1, sticky="ew", padx=10, pady=5)

        # ==========================================
        # BƯỚC 1: KHAI BÁO THAM SỐ
        # ==========================================
        frame_vars = ctk.CTkFrame(self.main_scroll)
        frame_vars.pack(fill="x", pady=(0, 10), ipadx=10, ipady=10)

        ctk.CTkLabel(frame_vars, text="BƯỚC 1: KHAI BÁO THAM SỐ", font=("Arial", 16, "bold"), text_color="#F39C12").pack(anchor="w", pady=(5, 5), padx=10)

        self.container_vars = ctk.CTkFrame(frame_vars, fg_color="transparent")
        self.container_vars.pack(fill="x", padx=10)

        btn_frame = ctk.CTkFrame(frame_vars, fg_color="transparent")
        btn_frame.pack(fill="x", padx=10, pady=5)
        ctk.CTkButton(btn_frame, text="+ Biến số (Khoảng)", fg_color="#2980B9", command=self.add_var_range).pack(side="left", padx=(0, 10))
        ctk.CTkButton(btn_frame, text="+ Biến số (Tập hợp)", fg_color="#16A085", command=lambda: self.add_var_list("Số")).pack(side="left", padx=(0, 10))
        ctk.CTkButton(btn_frame, text="+ Biến hàm (Tập hợp)", fg_color="#8E44AD", command=lambda: self.add_var_list("Hàm")).pack(side="left")

        # Sinh mẫu
        self.add_var_range("a", "2", "99", "1")
        self.add_var_list("Số", "b", "5, 10, 15, 20")
        self.add_var_list("Hàm", "f", "sin, cos")

        # ==========================================
        # BƯỚC 2: XƯỞNG CHẾ TẠO & TEST HÀM (ĐÃ NÂNG CẤP EVAL)
        # ==========================================
        frame_sandbox = ctk.CTkFrame(self.main_scroll, border_width=2, border_color="#27AE60")
        frame_sandbox.pack(fill="x", pady=(0, 10), ipadx=10, ipady=10)

        ctk.CTkLabel(frame_sandbox, text="BƯỚC 2: TẠO VÀ TEST HÀM", font=("Arial", 16, "bold"), text_color="#27AE60").pack(anchor="w", pady=(5, 5), padx=10)

        
        # --- BẮT ĐẦU CHÈN THÊM NÚT TỪ ĐIỂN ---
        help_frame = ctk.CTkFrame(frame_sandbox, fg_color="transparent")
        help_frame.pack(fill="x", padx=10, pady=(0, 5))
        ctk.CTkButton(help_frame, text="📖 Từ điển LaTeX", width=120, fg_color="#D35400", hover_color="#E67E22", command=self.show_latex_dict).pack(side="left", padx=(0, 10))
        ctk.CTkButton(help_frame, text="🐍 Từ điển Python (SymPy)", width=170, fg_color="#16A085", hover_color="#1ABC9C", command=self.show_python_dict).pack(side="left")
        # --- KẾT THÚC CHÈN NÚT TỪ ĐIỂN ---
        
        sb_input = ctk.CTkFrame(frame_sandbox, fg_color="transparent"); sb_input.pack(fill="x", padx=10, pady=5)
        ctk.CTkLabel(sb_input, text="Biểu thức LaTeX:").pack(side="left", padx=(0, 10))
        self.ent_sandbox = ctk.CTkTextbox(sb_input, height=60, wrap="char")
        self.ent_sandbox.pack(side="left", fill="x", expand=True)
        self.ent_sandbox.insert("0.0", r"\lim_{x \to 0}\frac{e^{@a@x}-1}{x} = @lim((exp(a*x)-1)/x, x, 0).doit()@")
        ctk.CTkButton(sb_input, text="👀 Vẽ Preview", fg_color="#2980B9", command=self.test_single_expression).pack(side="left", padx=10)
        ctk.CTkButton(sb_input, text="📋 Copy", width=80, fg_color="#E67E22", hover_color="#D35400", command=self.copy_raw_latex).pack(side="left")

        self.lbl_sandbox_res = ctk.CTkLabel(frame_sandbox, text="[Ảnh Preview sẽ hiện ở đây]", height=80, fg_color="#2B2B2B", corner_radius=5)
        self.lbl_sandbox_res.pack(fill="x", padx=10, pady=5)
        self.lbl_sandbox_debug = ctk.CTkLabel(frame_sandbox, text="", text_color="gray")
        self.lbl_sandbox_debug.pack()

        # ==========================================
        # BƯỚC 3: LẮP RÁP CÂU HỎI & ĐÁP ÁN
        # ==========================================
        frame_content = ctk.CTkFrame(self.main_scroll)
        frame_content.pack(fill="x", pady=(0, 10), ipadx=10, ipady=10)

        ctk.CTkLabel(frame_content, text="BƯỚC 3: LẮP RÁP VÀ LƯU", font=("Arial", 16, "bold"), text_color="#3498DB").pack(anchor="w", pady=(5, 5), padx=10)

        ctk.CTkLabel(frame_content, text="Đề bài:").pack(anchor="w", padx=10)
        self.txt_question = ctk.CTkTextbox(frame_content, height=80)
        self.txt_question.pack(fill="x", padx=10, pady=5)

        self.dynamic_frame = ctk.CTkFrame(frame_content, fg_color="transparent")
        self.dynamic_frame.pack(fill="x", padx=10)

        # 1. Khung Tự luận
        self.solution_frame = ctk.CTkFrame(self.dynamic_frame, fg_color="transparent")
        ctk.CTkLabel(self.solution_frame, text="HD Chấm Tự Luận:").pack(anchor="w")
        self.txt_solution = ctk.CTkTextbox(self.solution_frame, height=60)
        self.txt_solution.pack(fill="x", pady=5)

        # 2. Khung Trắc nghiệm Thường (Lưới Động)
        self.opts_frame = ctk.CTkFrame(self.dynamic_frame, fg_color="transparent")
        self.opts_grid = ctk.CTkFrame(self.opts_frame, fg_color="transparent"); self.opts_grid.pack(fill="x", pady=5)
        self.opt_entries = {}
        self.opt_widgets = [] 
        for _ in range(4): self.add_mcq_option()
        
        btn_mcq_frame = ctk.CTkFrame(self.opts_frame, fg_color="transparent"); btn_mcq_frame.pack(anchor="w", pady=(0, 5))
        ctk.CTkButton(btn_mcq_frame, text="+ Thêm đáp án", width=120, fg_color="#8E44AD", hover_color="#9B59B6", command=self.add_mcq_option).pack(side="left", padx=(0, 10))
        ctk.CTkButton(btn_mcq_frame, text="- Xóa đáp án cuối", width=120, fg_color="#C0392B", hover_color="#E74C3C", command=self.remove_mcq_option).pack(side="left")
        
        ctk.CTkLabel(self.opts_frame, text="Đáp án ĐÚNG (Nhập A, B, C...):").pack(anchor="w", pady=(5,0))
        self.ent_correct = ctk.CTkEntry(self.opts_frame, width=300); self.ent_correct.pack(anchor="w", pady=5)

        # 3. Khung Trắc nghiệm LOGIC (MỚI)
        self.logic_frame = ctk.CTkFrame(self.dynamic_frame, fg_color="transparent")
        ctk.CTkLabel(self.logic_frame, text="Tập đáp án khả thi (Ans Pool - Cách nhau bằng dấu phẩy):", text_color="#E67E22").pack(anchor="w")
        self.ent_ans_pool = ctk.CTkEntry(self.logic_frame)
        self.ent_ans_pool.pack(fill="x", pady=5)
        self.ent_ans_pool.insert("0", "Hội tụ, Phân kì, Bán hội tụ, Đan dấu")

        ctk.CTkLabel(self.logic_frame, text="Quy tắc chọn (Logic Rule) - Viết code Python định nghĩa biến 'correct_ans':", text_color="#E67E22").pack(anchor="w", pady=(5,0))
        self.txt_logic_rule = ctk.CTkTextbox(self.logic_frame, height=80, font=("Consolas", 13))
        self.txt_logic_rule.pack(fill="x", pady=5)
        self.txt_logic_rule.insert("0.0", "if a > 5:\n    correct_ans = 'Hội tụ'\nelse:\n    correct_ans = 'Phân kì'")

        btn_test_logic = ctk.CTkButton(self.logic_frame, text="⚙️ Test thử Logic ngay", fg_color="#F39C12", hover_color="#D35400", command=self.test_logic_rule)
        btn_test_logic.pack(anchor="w", pady=5)
        self.lbl_logic_res = ctk.CTkLabel(self.logic_frame, text="", text_color="gray")
        self.lbl_logic_res.pack(anchor="w")

        # NÚT LƯU CSDL
        ctk.CTkButton(self.main_scroll, text="💾 LƯU VÀO CƠ SỞ DỮ LIỆU", height=45, font=("Arial", 14, "bold"), fg_color="#27AE60", command=self.save_to_db).pack(fill="x", pady=10)
        
        self.toggle_options_frame(self.cb_qtype.get())

    # --- HÀM ẨN HIỆN KHUNG ---
    # --- HÀM ẨN HIỆN KHUNG ---
    def toggle_options_frame(self, choice):
        self.solution_frame.pack_forget()
        self.opts_frame.pack_forget()
        self.logic_frame.pack_forget()

        if choice == "Trắc nghiệm Logic":
            self.logic_frame.pack(fill="x")
        elif "Trắc nghiệm" in choice:
            self.opts_frame.pack(fill="x")
        else:
            self.solution_frame.pack(fill="x")

    # --- HÀM TEST LOGIC (Cho phép thầy cô thử xem code mình viết có chạy đúng không) ---
    def test_logic_rule(self):
        params = self.get_random_params()
        pool_str = self.ent_ans_pool.get().strip()
        logic_code = self.txt_logic_rule.get("0.0", "end").strip()

        if not pool_str or not logic_code:
            self.lbl_logic_res.configure(text="Lỗi: Hãy nhập Ans Pool và Logic Rule", text_color="red")
            return

        pool = [x.strip() for x in pool_str.split(",")]
        local_env = params.copy() # Bơm các tham số (VD: a=3) vào môi trường nội bộ

        try:
            # Dùng lệnh exec() để chạy khối code if/else của thầy cô
            exec(logic_code, {"__builtins__": {}}, local_env)
            
            if "correct_ans" not in local_env:
                self.lbl_logic_res.configure(text="Lỗi: Code của bạn phải gán giá trị cho biến 'correct_ans'!", text_color="red")
                return

            correct_ans = str(local_env["correct_ans"])
            if correct_ans not in pool:
                self.lbl_logic_res.configure(text=f"Cảnh báo: '{correct_ans}' không nằm trong Ans Pool!", text_color="#E67E22")
            
            wrongs = [ans for ans in pool if ans != correct_ans]
            
            # Hiển thị kết quả ra màn hình cho thầy cô yên tâm
            debug_str = f"✅ Với bộ số {params}:\n- Đáp án ĐÚNG được chọn: [{correct_ans}]\n- Đáp án SAI tự sinh: {wrongs}"
            self.lbl_logic_res.configure(text=debug_str, text_color="#27AE60")
        except Exception as e:
            self.lbl_logic_res.configure(text=f"Lỗi cú pháp Python trong logic: {e}", text_color="red")
    
    def add_mcq_option(self):
        current_count = len(self.opt_entries)
        if current_count >= 26: return 
        
        char = chr(65 + current_count) 
        row, col = current_count // 2, (current_count % 2) * 2 
        
        lbl = ctk.CTkLabel(self.opts_grid, text=f"{char}:")
        lbl.grid(row=row, column=col, sticky="e", padx=(0, 5), pady=5)
        ent = ctk.CTkEntry(self.opts_grid, width=300)
        ent.grid(row=row, column=col+1, sticky="w", padx=(0, 20), pady=5)
        
        self.opt_entries[char] = ent
        self.opt_widgets.append((char, lbl, ent)) # Lưu lại cụm widget để xóa

    def remove_mcq_option(self):
        if len(self.opt_widgets) > 2: # Giữ lại tối thiểu 2 đáp án A, B
            char, lbl, ent = self.opt_widgets.pop()
            lbl.destroy() # Xóa chữ cái
            ent.destroy() # Xóa ô nhập
            del self.opt_entries[char] # Xóa khỏi danh sách theo dõi

    # --- CÁC HÀM THÊM BIẾN ---
    def add_var_range(self, default_name="", default_start="", default_end="", default_step=""):
        row = ctk.CTkFrame(self.container_vars, fg_color="transparent"); row.pack(fill="x", pady=2)
        ctk.CTkLabel(row, text="Biến (Khoảng):").pack(side="left", padx=2)
        ent_name = ctk.CTkEntry(row, width=40); ent_name.pack(side="left", padx=2); ent_name.insert("0", default_name)
        ctk.CTkLabel(row, text="Từ:").pack(side="left", padx=2)
        ent_start = ctk.CTkEntry(row, width=40); ent_start.pack(side="left", padx=2); ent_start.insert("0", default_start)
        ctk.CTkLabel(row, text="Đến:").pack(side="left", padx=2)
        ent_end = ctk.CTkEntry(row, width=40); ent_end.pack(side="left", padx=2); ent_end.insert("0", default_end)
        ctk.CTkLabel(row, text="Bước:").pack(side="left", padx=2)
        ent_step = ctk.CTkEntry(row, width=40); ent_step.pack(side="left", padx=2); ent_step.insert("0", default_step)
        ctk.CTkButton(row, text="X", width=30, fg_color="#C0392B", command=row.destroy).pack(side="left", padx=10)
        self.vars_list.append({"type": "range", "name": ent_name, "start": ent_start, "end": ent_end, "step": ent_step, "frame": row})

    def add_var_list(self, label_prefix, default_name="", default_vals=""):
        row = ctk.CTkFrame(self.container_vars, fg_color="transparent"); row.pack(fill="x", pady=2)
        ctk.CTkLabel(row, text=f"Biến ({label_prefix}):").pack(side="left", padx=2)
        ent_name = ctk.CTkEntry(row, width=40); ent_name.pack(side="left", padx=2); ent_name.insert("0", default_name)
        ctk.CTkLabel(row, text="Tập hợp (cách nhau dấu ,):").pack(side="left", padx=2)
        ent_vals = ctk.CTkEntry(row, width=250); ent_vals.pack(side="left", padx=2, fill="x", expand=True); ent_vals.insert("0", default_vals)
        ctk.CTkButton(row, text="X", width=30, fg_color="#C0392B", command=row.destroy).pack(side="left", padx=10)
        self.vars_list.append({"type": "list", "name": ent_name, "vals": ent_vals, "frame": row})

    # --- HÀM VẼ ẢNH LATEX ---
    def render_latex_image(self, formula):
        try:
            fig = plt.figure(figsize=(7, 1.5), dpi=100)
            fig.patch.set_facecolor('#2B2B2B')
            if not formula.strip().startswith('$'): formula = f"${formula}$"
            plt.text(0.5, 0.5, formula, size=16, ha='center', va='center', color='white')
            plt.axis('off')
            buf = io.BytesIO()
            plt.savefig(buf, format='png', bbox_inches='tight', facecolor=fig.get_facecolor())
            buf.seek(0)
            img = Image.open(buf)
            ctk_img = ctk.CTkImage(light_image=img, dark_image=img, size=(img.width, img.height))
            self.lbl_sandbox_res.configure(image=ctk_img, text="")
            plt.close(fig)
        except Exception as e:
            self.lbl_sandbox_res.configure(image="", text=f"Lỗi vẽ ảnh: {e}")

    # --- THUẬT TOÁN TEST & PREVIEW ĐƯỢC NÂNG CẤP ---
    def get_random_params(self):
        current_vars = {}
        for v in self.vars_list:
            if v["frame"].winfo_exists():
                name = v["name"].get().strip()
                if v["type"] == "range":
                    try:
                        start, end, step = int(v["start"].get()), int(v["end"].get()), int(v["step"].get())
                        current_vars[name] = random.choice(range(start, end + 1, step))
                    except: pass
                elif v["type"] == "list":
                    vals = [x.strip() for x in v["vals"].get().split(',')]
                    if vals and vals[0]: current_vars[name] = random.choice(vals)
        return current_vars

    def test_single_expression(self):
        expr = self.ent_sandbox.get("0.0", "end").strip()
        if not expr: return
        
        params = self.get_random_params()
        self.lbl_sandbox_debug.configure(text=f"Đã bốc ngẫu nhiên: {params}")
        
        # --- BỘ TỪ ĐIỂN PYTHON (Đã gỡ bỏ bắt buộc tiền tố sp.) ---
        safe_env = {
            'x': sp.Symbol('x'), 'n': sp.Symbol('n'), 'y': sp.Symbol('y'),
            'lim': sp.limit, 'limit': sp.limit,
            'exp': sp.exp, 'sin': sp.sin, 'cos': sp.cos, 'tan': sp.tan,
            'asin': sp.asin, 'acos': sp.acos, 'atan': sp.atan,
            'pi': sp.pi, 'oo': sp.oo, 'sp': sp,
            'abs': sp.Abs, 'sqrt': sp.sqrt, 'root': sp.root,
            'integrate': sp.integrate, 'diff': sp.diff,
            'Sum': sp.Sum, 'simplify': sp.simplify, 'series': sp.series,
            'ln': sp.log, # Ép ln thành logarit tự nhiên mặc định của SymPy
            'log': lambda val, base=10: sp.log(val, base) # log không ghi cơ số sẽ mặc định là 10
        }

        def evaluate_match(match):
            inner_code = match.group(1).strip() 
            for k, v in params.items():
                inner_code = re.sub(rf'\b{k}\b', str(v), inner_code)
            try:
                result = eval(inner_code, {"__builtins__": {}}, safe_env)
                if isinstance(result, (sp.Basic, sp.MatrixBase)): 
                    # FIX TAYLOR: Nếu hàm có chữ 'series', ép SymPy in thứ tự tăng dần (rev-lex)
                    if "series" in inner_code:
                        return sp.latex(result, ln_notation=True, order='rev-lex')
                    return sp.latex(result, ln_notation=True) 
                return str(result)
            except:
                return str(inner_code)

        try:
            final_latex = re.sub(r'@(.*?)@', evaluate_match, expr)
            
            # --- XỬ LÝ LÀM ĐẸP CHUỖI LATEX ---
            final_latex = final_latex.replace("asin", r"\arcsin").replace("acos", r"\arccos")
            
            # 1. Khắc phục triệt để lỗi ngoặc kép của Logarit
            def clean_log(m):
                # Lột sạch các lớp vỏ \left(, \right) do SymPy tự sinh ra
                A = m.group(1).replace(r'\left(', '').replace(r'\right)', '').strip()
                B = m.group(2).replace(r'\left(', '').replace(r'\right)', '').strip()
                # Lột thêm một lớp ngoặc tròn thừa (nếu có)
                if A.startswith('(') and A.endswith(')'): A = A[1:-1]
                if B.startswith('(') and B.endswith(')'): B = B[1:-1]
                # Lắp ráp lại thành \log_B(A) sạch sẽ
                return rf'\log_{{{B}}}{{\left({A}\right)}}'
                
            final_latex = re.sub(r'\\frac\{\\ln\s*\{(.*?)\}\}\{\\ln\s*\{(.*?)\}\}', clean_log, final_latex)
            
            # 2. Xóa sạch các ngoặc kép vô duyên còn sót lại ở bất cứ đâu
            final_latex = final_latex.replace(r"\left(\left(", r"\left(").replace(r"\right)\right)", r"\right)")
            final_latex = final_latex.replace(r"((", r"(").replace(r"))", r")")
            
            # 3. Tối ưu hiển thị số mũ (Rút gọn x^1 thành x cho chuẩn Toán học)
            final_latex = re.sub(r'\^\{1\}', '', final_latex)
            final_latex = re.sub(r'\^1(?!\d)', '', final_latex)

            self.render_latex_image(final_latex)
        except Exception as e:
            self.lbl_sandbox_debug.configure(text=f"Lỗi: {e}")
    
    def copy_raw_latex(self):
        raw_text = self.ent_sandbox.get("0.0", "end").strip()
        if raw_text:
            self.clipboard_clear()
            self.clipboard_append(raw_text)
            self.update()
            self.lbl_sandbox_debug.configure(text="Đã copy biểu thức vào khay nhớ tạm!", text_color="#27AE60")

    # --- HÀM LƯU CSDL ---
    def save_to_db(self):
        week = self.cb_week.get().replace("Tuần ", "")
        topic = self.cb_topic.get()
        diff = self.cb_diff.get()
        q_type = self.cb_qtype.get()
        
        var_data = []
        for v in self.vars_list:
            if v["frame"].winfo_exists():
                if v["type"] == "range":
                    var_data.append({"type": "range", "name": v["name"].get(), "range": [v["start"].get(), v["end"].get(), v["step"].get()]})
                else:
                    var_data.append({"type": "list", "name": v["name"].get(), "set": v["vals"].get().split(',')})
        func_text = json.dumps(var_data, ensure_ascii=False) 
        
        latex_template = self.txt_question.get("0.0", "end").strip()
        solution_logic = ""
        options_json = ""
        
        if q_type == "Trắc nghiệm Logic":
            opts = {
                "is_logic_pool": True,
                "ans_pool": [x.strip() for x in self.ent_ans_pool.get().split(",")],
                "logic_rule": self.txt_logic_rule.get("0.0", "end").strip()
            }
            options_json = json.dumps(opts, ensure_ascii=False)
        elif "Trắc nghiệm" in q_type:
            opts = {}
            for char, ent in self.opt_entries.items():
                val = ent.get().strip()
                if val: opts[char] = val
            opts["correct"] = self.ent_correct.get().strip()
            options_json = json.dumps(opts, ensure_ascii=False)
        else:
            solution_logic = self.txt_solution.get("0.0", "end").strip()
        try:
            import database
            
            # Tách lấy số nguyên từ chuỗi độ khó (VD: "1 - Dễ" -> 1)
            diff_val = int(diff.split(" - ")[0])
            
            # Gọi ĐÚNG tên hàm insert_exercise và truyền chuẩn tham số
            database.insert_exercise(
                week_id=int(week), 
                topic_id=int(topic.split(" - ")[0]), 
                difficulty=diff_val, 
                function_text=func_text, 
                has_parameter=1, # Luôn là 1 vì template này dùng tham số động
                latex_template=latex_template, 
                q_type=q_type, 
                options=options_json, 
                logic=solution_logic
            )
            
            from tkinter import messagebox
            messagebox.showinfo("Thành công", "Đã lưu Template vào Ngân hàng đề!")
        except Exception as e:
            from tkinter import messagebox
            messagebox.showerror("Lỗi CSDL", f"Không thể lưu: {e}")

# --- BẮT ĐẦU DÁN 2 HÀM TỪ ĐIỂN ---
    def show_latex_dict(self):
        win = ctk.CTkToplevel(self)
        win.title("Từ điển câu lệnh LaTeX")
        win.geometry("650x550")
        win.attributes("-topmost", True) # Giữ cửa sổ luôn nổi lên trên
        
        txt = ctk.CTkTextbox(win, font=("Consolas", 14), wrap="word")
        txt.pack(fill="both", expand=True, padx=10, pady=10)
        
        content = """📚 TỪ ĐIỂN LATEX CƠ BẢN DÀNH CHO GIÁO VIÊN

1. Phân số: 
   - Cú pháp: \dfrac{Tử}{Mẫu}  (hoặc \\frac{}{})
   - Ví dụ:   \dfrac{1}{x+1}

2. Lũy thừa & Chỉ số dưới:
   - Cú pháp: Cơ_số^{Mũ} hoặc Biến_{Chỉ_số}
   - Ví dụ:   x^2,  e^{5x},  u_n,  x_{12}

3. Giới hạn (Limit):
   - Cú pháp: \lim_{biến \\to giá_trị}
   - Ví dụ:   \lim_{x \\to 0},  \lim_{n \\to \infty}

4. Tích phân (Integral):
   - Cú pháp: \int_{Cận_dưới}^{Cận_trên}
   - Ví dụ:   \int_{0}^{\pi} \sin(x) dx

5. Tổng Sigma:
   - Cú pháp: \sum_{Chỉ_số_dưới}^{Chỉ_số_trên}
   - Ví dụ:   \sum_{n=1}^{\infty} \dfrac{1}{n^2}

6. Các ký hiệu đặc biệt:
   - Vô cùng:       \infty (hoặc +\infty)
   - Số Pi:         \pi
   - Dấu nhân:      \\times
   - Dấu cộng trừ:  \pm
   - Căn bậc hai:   \sqrt{x}
   - Căn bậc n:     \sqrt[n]{x}

MẸO: Khung test (Sandbox) đã tự động xử lý hình ảnh, nhưng khi dán xuống khung Đề bài/Đáp án để xuất file, hãy nhớ bọc công thức giữa 2 dấu $ (ví dụ: $\dfrac{1}{2}$).
"""
        txt.insert("0.0", content)
        txt.configure(state="disabled") # Khóa chỉ cho phép Copy, không cho gõ bậy vào

    def show_python_dict(self):
        win = ctk.CTkToplevel(self)
        win.title("Từ điển câu lệnh Python (SymPy)")
        win.geometry("750x600")
        win.attributes("-topmost", True)
        
        txt = ctk.CTkTextbox(win, font=("Consolas", 14), wrap="word")
        txt.pack(fill="both", expand=True, padx=10, pady=10)
        
        content = """🐍 TỪ ĐIỂN PYTHON (SYMPY) ĐỂ TÍNH TOÁN TRONG @...@

CHÚ Ý: Mọi biểu thức toán học muốn phần mềm tự tính thì phải kẹp giữa @...@.
Trong môi trường này, 'x' và 'n' đã được cấu hình sẵn là biến số.

1. Phép toán cơ bản:
   - Lũy thừa: Dùng ** (KHÔNG dùng ^). Ví dụ: a**2 (a bình phương)
   - Nhân chia: Phải có dấu * rõ ràng (Ví dụ: 2*x thay vì 2x)
   - Vô cực: "oo" (gõ hai chữ o viết thường)

1.1 Hàm số mũ & Logarit:
   - Hàm căn bậc n: sp.root(x, n) hoặc x**(1/n)
   - Logarit cơ số b: sp.log(x, b) hoặc log(x, b)
   - Logarit tự nhiên: sp.log(x) hoặc log(x)
   
2. Các hàm Lượng giác & Cơ bản:
   - sin(x), cos(x), tan(x)
   - exp(x)  (tương đương e^x)
   - abs(x)  (trị tuyệt đối)
   - log(x)  (logarit tự nhiên ln)
   - sqrt(x) (căn bậc 2)
   - pi      (số Pi)
   - oo      (Vô cực, gõ hai chữ o viết thường)

3. Tính Giới hạn (Limit):
   - Cú pháp: @lim(biểu_thức, biến, giá_trị).doit()@
   - Ví dụ:   @lim((exp(a*x)-1)/x, x, 0).doit()@

4. Tính Tích phân (Integral):
   - Cú pháp:               @sp.integrate(biểu_thức, (biến, cận_dưới, cận_trên))@
   - Tích phân bất định:    @sp.integrate(biểu_thức, biến)@
   - Ví dụ:                 @sp.integrate(x**2, (x, 0, a))@

4.1 Tích phân bội:
    - Cú pháp: @sp.integrate(biểu_thức, (x, x_min, x_max), (y, y_min, y_max))@
    - Ví dụ:   @sp.integrate(x*y, (x, 0, 1), (y, 0, 2))@

5. Tính Đạo hàm (Derivative):
   - Cú pháp:           @sp.diff(biểu_thức, biến)@
   - Bậc 2 trở lên:     @sp.diff(biểu_thức, biến, bậc)@
   - Đạo hàm hỗn hợp:   @sp.diff(biểu_thức, biến1, biến2)@
   - Ví dụ:             @sp.diff(sin(a*x), x)@

6. Tính Tổng chuỗi số (Sum):
   - Cú pháp: @sp.Sum(biểu_thức, (biến, từ, đến)).doit()@
   - Ví dụ:   @sp.Sum(a * (1/2)**n, (n, 1, oo)).doit()@

7. Rút gọn biểu thức (Simplify):
   - Cú pháp: @sp.simplify(biểu_thức)@
   - Ví dụ:   @sp.simplify(sin(x)**2 + cos(x)**2)@

8. Khai triển Taylor/Maclaurin:
   - Cú pháp: @sp.series(biểu_thức, biến, điểm_phát_triển, bậc).removeO()@
   - Ví dụ:   @sp.series(exp(x), x, 0, 5).removeO()@
   - Có thể xoá removeO() nếu muốn giữ lại phần dư (O(x^n))

LƯU Ý: CÁC HÀM TRÊN CHỈ LÀ MỘT PHẦN NHỎ TRONG SYMPY. ĐỂ KHÁM PHÁ THÊM, VUI LÒNG THAM KHẢO TÀI LIỆU CHÍNH THỨC: https://docs.sympy.org/latest/index.html
CÁC HÀM TRÊN KHI KHÔNG HOẠT ĐỘNG HÃY THÊM ĐẦU "sp." VÀO TRƯỚC TÊN HÀM (ví dụ: sp.exp, sp.sin) HOẶC THỬ CÁC BIẾN SỐ ĐÃ KHAI BÁO TRONG BƯỚC 1.
"""
        txt.insert("0.0", content)
        txt.configure(state="disabled")
    # --- KẾT THÚC DÁN 2 HÀM TỪ ĐIỂN ---

if __name__ == "__main__":
    # Tạo một cửa sổ ảo để chứa Frame nếu chạy file này trực tiếp
    app = ctk.CTk()
    app.title("Test Độc Lập Template Builder")
    app.geometry("1100x900")
    frame = TemplateBuilderIDE(app)
    frame.pack(fill="both", expand=True)
    app.mainloop()