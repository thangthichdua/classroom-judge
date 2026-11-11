"""Phân tích biểu thức toán an toàn cho bài đại số động.

Không dùng eval hay sympy.parse_expr (bên trong cũng gọi eval): biểu thức được đọc thành
cây cú pháp Python (ast), chỉ cho phép các nút toán học trong danh sách trắng, rồi tự dựng
biểu thức SymPy với evaluate=False. Dùng cho đáp án của giảng viên (tuần 7) và đáp án của
sinh viên (AlgebraGrader, tuần 8).
"""

import ast
import hashlib
import math
import random
import re

import sympy

MAX_LENGTH = 500

FUNCTIONS = {
    "sqrt": sympy.sqrt,
    "exp": sympy.exp,
    "log": sympy.log,
    "ln": sympy.log,
    "sin": sympy.sin,
    "cos": sympy.cos,
    "tan": sympy.tan,
    "asin": sympy.asin,
    "acos": sympy.acos,
    "atan": sympy.atan,
    "sinh": sympy.sinh,
    "cosh": sympy.cosh,
    "tanh": sympy.tanh,
    "abs": sympy.Abs,
}
CONSTANTS = {"pi": sympy.pi, "E": sympy.E}
RESERVED = set(FUNCTIONS) | set(CONSTANTS)


def _neg(x):
    return sympy.Mul(-1, x, evaluate=False)


_BINARY = {
    ast.Add: lambda a, b: sympy.Add(a, b, evaluate=False),
    ast.Sub: lambda a, b: sympy.Add(a, _neg(b), evaluate=False),
    ast.Mult: lambda a, b: sympy.Mul(a, b, evaluate=False),
    ast.Div: lambda a, b: sympy.Mul(a, sympy.Pow(b, -1, evaluate=False), evaluate=False),
    ast.Pow: lambda a, b: sympy.Pow(a, b, evaluate=False),
    ast.BitXor: lambda a, b: sympy.Pow(a, b, evaluate=False),  # cho phép viết x^2 như trên giấy
}


def parse_math(text: str, variables: set[str]) -> sympy.Expr:
    """Trả về biểu thức SymPy; ném ValueError (thông báo tiếng Việt) nếu không hợp lệ.

    Không tính toán gì (evaluate=False), nên `9**9**9` không làm treo máy chủ ở bước này.
    """
    if len(text) > MAX_LENGTH:
        raise ValueError(f"Biểu thức dài quá {MAX_LENGTH} ký tự")
    try:
        tree = ast.parse(text.strip(), mode="eval")
    except SyntaxError:
        raise ValueError("Biểu thức không hợp lệ") from None
    symbols = {name: sympy.Symbol(name) for name in variables}

    def build(node: ast.AST) -> sympy.Expr:
        if isinstance(node, ast.Constant) and type(node.value) in (int, float):
            return sympy.Integer(node.value) if isinstance(node.value, int) else sympy.Float(node.value)
        if isinstance(node, ast.Name):
            if node.id in symbols:
                return symbols[node.id]
            if node.id in CONSTANTS:
                return CONSTANTS[node.id]
            raise ValueError(f"Tên không xác định: {node.id}")
        if isinstance(node, ast.BinOp) and type(node.op) in _BINARY:
            return _BINARY[type(node.op)](build(node.left), build(node.right))
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
            operand = build(node.operand)
            return _neg(operand) if isinstance(node.op, ast.USub) else operand
        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id in FUNCTIONS
            and not node.keywords
            and len(node.args) == 1
        ):
            return FUNCTIONS[node.func.id](build(node.args[0]), evaluate=False)
        raise ValueError(f"Không cho phép trong biểu thức: {ast.unparse(node)[:40]}")

    return build(tree.body)


# ---------------------------------------------------------------- AlgebraGrader (tuần 8)
#
# Giá trị số được tính bằng float trên chính cây SymPy chưa rút gọn, KHÔNG dùng evalf/simplify:
# đo thử cho thấy evalf treo (> 5 s) với 9**9**9**9, exp(exp(exp(100))) và cả tích 200 thừa số 2*2*...*1,
# trong khi đây là đầu vào sinh viên gõ tùy ý. Phép float tràn số thì báo lỗi ngay (OverflowError).
# Đáp án là một số nên so khớp số với sai số tương đối (tuần 4) đã bao gồm trường hợp bằng nhau chính xác.

BAD_SEED_RETRIES = 20  # K của tuần 4

_FLOAT = {
    sympy.exp: math.exp,
    sympy.log: math.log,
    sympy.sin: math.sin,
    sympy.cos: math.cos,
    sympy.tan: math.tan,
    sympy.asin: math.asin,
    sympy.acos: math.acos,
    sympy.atan: math.atan,
    sympy.sinh: math.sinh,
    sympy.cosh: math.cosh,
    sympy.tanh: math.tanh,
    sympy.Abs: abs,
}


def evaluate(expr: sympy.Expr, env: dict[str, float]) -> float:
    """Giá trị thực hữu hạn của biểu thức; ValueError nếu không xác định (chia 0, log(0), số phức, tràn số)."""

    def ev(e) -> float:
        if e.is_Symbol:
            return float(env[e.name])
        if e.is_Number or e.is_NumberSymbol:
            return float(e)
        if isinstance(e, sympy.Add):
            return math.fsum(ev(a) for a in e.args)
        if isinstance(e, sympy.Mul):
            return math.prod(ev(a) for a in e.args)
        if isinstance(e, sympy.Pow):
            return ev(e.base) ** ev(e.exp)
        return _FLOAT[e.func](ev(e.args[0]))

    try:
        value = ev(expr)
    except (OverflowError, ValueError, ZeroDivisionError, RecursionError):
        raise ValueError("Biểu thức không có giá trị xác định") from None
    if isinstance(value, complex) or not math.isfinite(value):
        raise ValueError("Biểu thức không có giá trị xác định")
    return value


def _tidy(x: float) -> int | float:
    x = round(x, 12)  # 0.1 + 2*0.1 -> 0.3 thay vì 0.30000000000000004
    return int(x) if x.is_integer() else x


def generate_instance(variables, solution_expr: str, assignment_id: int, student_id: int):
    """(seed, tham số, nghiệm) tái lập được từ (bài, sinh viên); bỏ "bad seed" tối đa K lần."""
    base = int.from_bytes(hashlib.sha256(f"{assignment_id}:{student_id}".encode()).digest()[:8], "big") >> 2
    for k in range(BAD_SEED_RETRIES):
        rng = random.Random(base + k)
        env: dict[str, int | float] = {}
        try:
            for v in variables:
                d = v.domain_spec
                if v.kind == "RANGE":
                    steps = int((d["max"] - d["min"]) / d["step"] + 1e-9)
                    env[v.name] = _tidy(d["min"] + d["step"] * rng.randint(0, steps))
                elif v.kind == "SET":
                    env[v.name] = rng.choice(d["values"])
                else:
                    env[v.name] = _tidy(evaluate(parse_math(d["expr"], set(env)), env))
            answer = evaluate(parse_math(solution_expr, set(env)), env)
        except ValueError:
            continue
        return base + k, env, answer
    raise ValueError(f"Không sinh được bộ tham số hợp lệ sau {BAD_SEED_RETRIES} lần: cần sửa miền giá trị của biến")


def render(template: str, params: dict) -> str:
    r"""Thế tham số vào mẫu LaTeX, giữ ngoặc: `\int_0^{a} x^{n}` -> `\int_0^{3} x^{2}`, `rac{1}{b}` -> `rac{1}{12}`."""

    def sub(m: re.Match) -> str:
        if m[1] not in params:
            return m[0]
        v = params[m[1]]
        return "{" + (str(v) if isinstance(v, int) else format(v, ".10g")) + "}"

    return re.sub(r"\{([A-Za-z][A-Za-z0-9_]*)\}", sub, template)


def is_correct(answer_text: str, correct: float, tolerance: float) -> bool:
    """ValueError nếu đáp án sai cú pháp hoặc không xác định (không tính là một lượt nộp)."""
    value = evaluate(parse_math(answer_text, set()), {})
    return abs(value - correct) <= tolerance * max(1.0, abs(correct))
