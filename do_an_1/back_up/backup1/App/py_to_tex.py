import sympy as sp
import random
import json
import os
import subprocess
import customtkinter as ctk
from tkinter import filedialog, messagebox
import configparser

#Bộ nhớ
CONFIG_FILE = "settings.ini"
HISTORY_FILE = "question_history.json"
config = configparser.ConfigParser()

def save_config(section, key, value):
    if not config.has_section(section): config.add_section(section)
    config.set(section, key, value)
    with open(CONFIG_FILE, 'w', encoding='utf-8') as f: config.write(f)

#Toán
def get_selected_combinations(selected_funcs):
    combinations = []
    for f in selected_funcs:
        for a in range(1, 11):
            for b in range(1, 11):
                for c in range(1, 6):
                    combinations.append(f"{f}|a{a}|b{b}|c{c}")
    return combinations

def to_ordered_latex(poly, var):
    terms = sp.Add.make_args(poly)
    sorted_terms = sorted(terms, key=lambda t: sp.degree(t, gen=var))
    latex_str = ""
    for i, term in enumerate(sorted_terms):
        t_latex = sp.latex(term).replace(r'\operatorname{asin}', r'\arcsin').replace(r'\operatorname{atan}', r'\arctan').replace(r'\operatorname{acos}', r'\arccos')
        if i > 0 and not t_latex.startswith('-'): latex_str += " + " + t_latex
        else: latex_str += " " + t_latex
    return latex_str

def generate_question_data(combo_id):
    f_str, a_str, b_str, c_str = combo_id.split("|")
    x = sp.Symbol('x')
    a, b, c = int(a_str[1:]), int(b_str[1:]), int(c_str[1:])
    
    # Map string sang SymPy object
    func_map = {
        "1/(1-x)": 1/(1-x), "1/(1+x)": 1/(1+x), "exp(x)": sp.exp(x),
        "sin(x)": sp.sin(x), "cos(x)": sp.cos(x), "sinh(x)": sp.sinh(x),
        "cosh(x)": sp.cosh(x), "arctan(x)": sp.atan(x), "arcsin(x)": sp.asin(x),
        "arccos(x)": sp.acos(x), "log(1+x)": sp.log(1+x), "log(1-x)": sp.log(1-x), 
        "(1+x)^k": (1+x)**random.randint(2,5)
    }
    
    f_x = func_map[f_str]
    y = (a * x + b) * f_x
    true_poly = sp.series(y, x, 0, c + 1).removeO()
    
    # Tạo nhiễu
    opts = [true_poly, true_poly*-1, true_poly.subs(x, -x), true_poly + x**c]
    random.shuffle(opts)
    
    return {
        "latex_f": sp.latex(f_x).replace(r'\operatorname{asin}', r'\arcsin').replace(r'\operatorname{atan}', r'\arctan').replace(r'\operatorname{acos}', r'\arccos'),
        "a": a, "b": b, "c": c,
        "options": [f"{to_ordered_latex(o, x)} + o(x^{c})" for o in opts],
        "ans": "ABCD"[opts.index(true_poly)]
    }

# --- PHẦN 3: GIAO DIỆN (ĐẦU BẾP) ---
class MaclaurinApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("HUST Maclaurin PDF Generator")
        self.geometry("700x750")
        ctk.set_appearance_mode("system")

        # Load Paths
        config.read(CONFIG_FILE, encoding='utf-8')
        self.path_de = ctk.StringVar(value=config.get('Paths', 'de', fallback=os.getcwd()))
        self.path_da = ctk.StringVar(value=config.get('Paths', 'da', fallback=os.getcwd()))

        # UI Layout
        ctk.CTkLabel(self, text="CÀI ĐẶT TẠO ĐỀ THI", font=("Arial", 22, "bold")).pack(pady=15)

        # Khung chọn hàm
        self.f_frame = ctk.CTkFrame(self)
        self.f_frame.pack(fill="x", padx=20, pady=10)
        ctk.CTkLabel(self.f_frame, text="Chọn hàm số muốn xuất hiện:").grid(row=0, column=0, columnspan=3, pady=5)
        
        self.funcs = ["1/(1-x)", "1/(1+x)", "exp(x)", "sin(x)", "cos(x)", "arctan(x)", "arcsin(x)", "arccos(x)", "log(1+x)", "(1+x)^k"]
        self.vars = {}
        for i, f in enumerate(self.funcs):
            v = ctk.BooleanVar(value=True)
            ctk.CTkCheckBox(self.f_frame, text=f, variable=v).grid(row=(i//4)+1, column=i%4, padx=10, pady=5)
            self.vars[f] = v

        # Khung cấu hình số lượng & mã đề
        self.c_frame = ctk.CTkFrame(self)
        self.c_frame.pack(fill="x", padx=20, pady=10)
        ctk.CTkLabel(self.c_frame, text="Số câu:").grid(row=0, column=0, padx=10)
        self.ent_num = ctk.CTkEntry(self.c_frame, width=60); self.ent_num.insert(0, "10"); self.ent_num.grid(row=0, column=1)
        ctk.CTkLabel(self.c_frame, text="Mã đề (001-100):").grid(row=0, column=2, padx=10)
        self.ent_code = ctk.CTkEntry(self.c_frame, width=60); self.ent_code.insert(0, "001"); self.ent_code.grid(row=0, column=3)

        # Khung chọn đường dẫn
        self.p_frame = ctk.CTkFrame(self)
        self.p_frame.pack(fill="x", padx=20, pady=10)
        ctk.CTkButton(self.p_frame, text="Chọn nơi lưu ĐỀ", command=lambda: self.set_path('de')).grid(row=0, column=0, pady=10, padx=10)
        ctk.CTkLabel(self.p_frame, textvariable=self.path_de, font=("Arial", 10)).grid(row=0, column=1)
        ctk.CTkButton(self.p_frame, text="Chọn nơi lưu ĐÁP ÁN", command=lambda: self.set_path('da')).grid(row=1, column=0, pady=10, padx=10)
        ctk.CTkLabel(self.p_frame, textvariable=self.path_da, font=("Arial", 10)).grid(row=1, column=1)

        # Nút thực hiện
        ctk.CTkButton(self, text="XUẤT PDF NGAY", height=50, fg_color="#1f538d", command=self.run_generate).pack(pady=30)
        if os.path.exists("logo.ico"):
            self.after(200, lambda: self.iconbitmap("logo.ico"))
    def set_path(self, mode):
        p = filedialog.askdirectory()
        if p:
            if mode == 'de': self.path_de.set(p)
            else: self.path_da.set(p)
            save_config('Paths', mode, p)

    def run_generate(self):
        try:
            num = int(self.ent_num.get())
            ma_de = self.ent_code.get().zfill(3)
            sel_funcs = [f for f, v in self.vars.items() if v.get()]
            
            if not sel_funcs: return messagebox.showerror("Lỗi", "Hãy chọn ít nhất 1 hàm số!")

            # Lấy lịch sử
            history = []
            if os.path.exists(HISTORY_FILE):
                with open(HISTORY_FILE, "r") as f: history = json.load(f)

            combos = [c for c in get_selected_combinations(sel_funcs) if c not in history]
            if len(combos) < num:
                messagebox.showinfo("Thông báo", "Hết kho đề cho các hàm đã chọn. Đang reset lịch sử...")
                history = []
                combos = get_selected_combinations(sel_funcs)

            chosen = random.sample(combos, num)
            
            # Soạn thảo LaTeX
            exam_body = r"\begin{enumerate}" + "\n"
            key_body = r"\begin{enumerate}" + "\n"

            for i, c_id in enumerate(chosen, 1):
                d = generate_question_data(c_id)
                exam_body += rf"\item Tìm khai triển Maclaurin của $f(x) = ({d['a']}x + {d['b']}){d['latex_f']}$ đến bậc $x^{{{d['c']}}}$.\\" + "\n"
                exam_body += r"\begin{tabular}{ll}" + f"A. ${d['options'][0]}$ & B. ${d['options'][1]}$ \\\\ C. ${d['options'][2]}$ & D. ${d['options'][3]}$" + r"\end{tabular} \vspace{10pt}" + "\n"
                key_body += rf"\item Câu {i}: \textbf{{{d['ans']}}}" + "\n"
                history.append(c_id)

            exam_body += r"\end{enumerate}"
            key_body += r"\end{enumerate}"

            # Xuất file
            self.export_pdf(self.path_de.get(), f"De_Thi_Ma_{ma_de}", exam_body, f"ĐỀ THI MÃ SỐ {ma_de}")
            self.export_pdf(self.path_da.get(), f"Dap_An_Ma_{ma_de}", key_body, f"ĐÁP ÁN MÃ SỐ {ma_de}")

            with open(HISTORY_FILE, "w") as f: json.dump(history, f)
            messagebox.showinfo("Xong!", f"Đã tạo thành công mã đề {ma_de}")

        except Exception as e: messagebox.showerror("Lỗi", str(e))

    def export_pdf(self, folder, fname, content, title):
        # Lưu thư mục hiện tại để quay lại sau khi xong
        prev_dir = os.getcwd()
        try:
            # Di chuyển vào thư mục lưu file
            os.chdir(folder)
            tex_file = f"{fname}.tex"
            
            # Nội dung LaTeX với cấu trúc hỗ trợ tiếng Việt tốt nhất cho pdflatex
            latex_template = r"""\documentclass[12pt]{article}
\usepackage[utf8]{inputenc}
\usepackage[utf8]{vietnam} % Gói quan trọng nhất để không lỗi font tiếng Việt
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
            # Ghi file .tex với encoding utf-8
            with open(tex_file, "w", encoding="utf-8") as f:
                f.write(latex_template)
            
            # Chạy lệnh biên dịch pdflatex
            # Chế độ nonstopmode giúp bỏ qua các lỗi nhỏ để tiếp tục biên dịch
            result = subprocess.run(
                ["pdflatex", "-interaction=nonstopmode", tex_file], 
                stdout=subprocess.DEVNULL, 
                stderr=subprocess.DEVNULL
            )
            
            # Dọn dẹp các file rác sau khi biên dịch thành công
            for ext in [".tex", ".aux", ".log"]:
                temp_file = fname + ext
                if os.path.exists(temp_file):
                    os.remove(temp_file)
            
            print(f"Đã xuất thành công: {fname}.pdf")
            
        except Exception as e:
            print(f"Lỗi tại export_pdf: {e}")
        finally:
            # Luôn quay lại thư mục gốc của App để không làm hỏng logic lưu file json/ini
            os.chdir(prev_dir)

if __name__ == "__main__":
    app = MaclaurinApp()
    app.mainloop()