"""Assignment Toán tổng hợp cho buổi báo cáo: đủ dạng câu (điền số, một đáp án, nhiều đáp án, logic, nộp tệp)
và đủ chủ đề (tích phân, đạo hàm, giới hạn, chuỗi, ma trận, phương trình). Mọi câu có tham số, nên mỗi sinh viên
nhận một đề riêng."""


def R(name, lo, hi, step=1):
    return {"name": name, "kind": "RANGE", "domain_spec": {"min": lo, "max": hi, "step": step}}


def S(name, *values):
    return {"name": name, "kind": "SET", "domain_spec": {"values": list(values)}}


def q(title, template, variables, solution="", qtype="NUMERIC", options=(), correct=(), rule="", columns=1, score=1,
      tol=1e-6):
    spec = {"latex_template": template, "question_type": qtype, "max_attempts": 3, "variables": variables,
            "options": list(options), "correct": list(correct), "logic_rule": rule, "columns": columns,
            "tolerance": tol}
    if qtype == "NUMERIC":
        spec["solution_expr"] = solution
    return {"title": title, "type": "ALGEBRA", "max_score": str(score), "algebra": spec}


MAT2 = r"$A = \begin{pmatrix} {a} & {b} \\ {c} & {d} \end{pmatrix}$"

MATH_ITEMS = [
    # ---- Tích phân
    q("Tích phân xác định",
      r"Tính tích phân $\displaystyle I = \int_0^{a} x^{n}\,dx$.",
      [R("a", 2, 9), S("n", 1, 2, 3, 4)], "integrate(x**n, (x, 0, a))"),
    q("Tích phân từng phần",
      r"Tính $\displaystyle I = \int_0^{1} x\,e^{{a} x}\,dx$ (làm tròn 4 chữ số thập phân).",
      [R("a", 1, 5)], "integrate(x*exp(a*x), (x, 0, 1))", tol=1e-4),
    q("Tích phân lượng giác",
      r"Tính $\displaystyle I = \int_0^{\pi} x \sin({k} x)\,dx$ (làm tròn 4 chữ số thập phân).",
      [R("k", 1, 6)], "integrate(x*sin(k*x), (x, 0, pi))", tol=1e-4),
    q("Tích phân suy rộng hội tụ không?",
      r"Xét tích phân suy rộng $\displaystyle \int_1^{+\infty} \frac{dx}{x^{p}}$.",
      [S("p", 0.5, 1, 1.5, 2, 3)], qtype="LOGIC",
      options=["Hội tụ", "Phân kì", "Không xác định", "Hội tụ khi và chỉ khi p < 1"],
      rule="if p > 1:\n    correct_ans = 'Hội tụ'\nelse:\n    correct_ans = 'Phân kì'"),
    # ---- Đạo hàm
    q("Đạo hàm tại một điểm",
      r"Cho $f(x) = {a}x^{3} + {b}x^{2} - {c}x + 1$. Tính $f'({p})$.",
      [R("a", 1, 5), R("b", 1, 6), R("c", 1, 9), R("p", 1, 3)], "3*a*p**2 + 2*b*p - c"),
    q("Đạo hàm của tích",
      r"Đạo hàm của $y = x^{n} e^{{a} x}$ là:",
      [S("n", 2, 3, 4), R("a", 2, 5)], qtype="SINGLE", columns=2,
      options=["@diff(x**n*exp(a*x), x)@", "@n*x**(n-1)*exp(a*x)@", "@a*x**n*exp(a*x)@", "@n*a*x**(n-1)*exp(a*x)@"],
      correct=[0]),
    q("Đạo hàm cấp hai",
      r"Cho $y = \sin({a} x) + x^{3}$. Tính $y''$ tại $x = {p}$ (làm tròn 4 chữ số thập phân).",
      [R("a", 1, 4), R("p", 1, 3)], "-a**2*sin(a*p) + 6*p", tol=1e-4),
    # ---- Giới hạn, chuỗi
    q("Giới hạn",
      r"Tính $\displaystyle \lim_{x \to 0} \frac{e^{{a} x} - 1}{\sin({b} x)}$.",
      [R("a", 1, 9), R("b", 1, 9)], "lim((exp(a*x) - 1)/sin(b*x), x, 0)"),
    q("Tổng chuỗi hình học",
      r"Tính tổng $\displaystyle \sum_{k=0}^{\infty} \left(\frac{1}{a}\right)^{k}$.",
      [R("a", 2, 9)], "a/(a - 1)"),
    q("Chuỗi số hội tụ không?",
      r"Xét chuỗi $\displaystyle \sum_{n=1}^{\infty} \frac{1}{n^{p}}$.",
      [S("p", 0.5, 1, 1.5, 2, 3)], qtype="LOGIC",
      options=["Hội tụ", "Phân kì", "Bán hội tụ", "Không xác định"],
      rule="if p > 1:\n    correct_ans = 'Hội tụ'\nelse:\n    correct_ans = 'Phân kì'"),
    # ---- Ma trận
    q("Định thức ma trận 2x2",
      f"Cho {MAT2}. Tính $\\det A$.",
      [R("a", 2, 9), R("b", 2, 9), R("c", 2, 9), R("d", 2, 9)], "a*d - b*c"),
    q("Định thức ma trận 3x3",
      r"Tính định thức $\begin{vmatrix} {a} & 1 & 0 \\ 2 & {b} & 1 \\ 0 & 3 & {c} \end{vmatrix}$.",
      [R("a", 2, 6), R("b", 2, 6), R("c", 2, 6)], "a*(b*c - 3) - 1*(2*c)"),
    q("Vết của bình phương ma trận",
      f"Cho {MAT2}. Tính $\\operatorname{{tr}}(A^{{2}})$.",
      [R("a", 2, 6), R("b", 2, 6), R("c", 2, 6), R("d", 2, 6)], "a**2 + 2*b*c + d**2"),
    q("Ma trận khả nghịch không?",
      f"Cho {MAT2}. Ma trận $A$:",
      [S("a", 2, 3), S("b", 2, 4), S("c", 2, 3), S("d", 3, 4, 6)], qtype="LOGIC",
      options=["Khả nghịch", "Không khả nghịch", "Chưa đủ dữ kiện"],
      rule="if a*d - b*c == 0:\n    correct_ans = 'Không khả nghịch'\nelse:\n    correct_ans = 'Khả nghịch'"),
    # ---- Phương trình
    q("Nghiệm phương trình bậc hai (nhiều đáp án)",
      r"Chọn tất cả các nghiệm của $x^{2} - @a + b@x + @a*b@ = 0$.",
      [R("a", 1, 5), R("b", 6, 9)], qtype="MULTIPLE", columns=4,
      options=["@a@", "@b@", "@a + b@", "@-a@"], correct=[0, 1]),
    q("Hệ phương trình tuyến tính",
      r"Giải hệ $\begin{cases} x + y = {s} \\ x - y = {t} \end{cases}$. Nhập giá trị của $x$.",
      [R("s", 4, 20, 2), R("t", 0, 4, 2)], "(s + t)/2"),
]

FILE_ITEM = {
    "title": "Chứng minh (nộp tệp)", "type": "REGULAR", "max_score": "4", "score_policy": "LAST",
    "description": "Chứng minh bất đẳng thức e^x ≥ 1 + x với mọi x thực. Viết tay rồi chụp ảnh, hoặc gõ LaTeX "
                   "và nộp tệp PDF. Giảng viên chấm tay.",
}
