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


LETTERS = "ABCDEFGHIJ"


def base_seed(assignment_id: int, student_id: int) -> int:
    return int.from_bytes(hashlib.sha256(f"{assignment_id}:{student_id}".encode()).digest()[:8], "big") >> 2


def generate_instance(alg, assignment_id: int, student_id: int) -> dict:
    """Đề của một sinh viên, tái lập được từ (bài, sinh viên): seed, params, statement, choices, answer.

    Bỏ "bad seed" tối đa K lần: tham số làm đáp án không xác định, khối @...@ lỗi, hoặc hai phương án
    trắc nghiệm trùng nhau (Auto-Reroll của đồ án 1).
    """
    base = base_seed(assignment_id, student_id)
    return _reroll(base, lambda rng, env: {"params": env, **_build(alg, env, rng)}, alg.variables)


def preview_template(variables, template: str, options: list[str], seed: int) -> dict:
    """Xem trước lúc soạn đề (Preview của đồ án 1): bốc tham số, tính @...@ và dọn biểu thức y như đề thật,
    phương án giữ thứ tự soạn; không cần đáp án nên gõ dở vẫn xem được."""
    return _reroll(seed, lambda rng, env: {
        "params": env, "statement": fill(template, env), "choices": [wrap_math(fill(o, env)) for o in options],
    }, variables)


def _reroll(base: int, build, variables) -> dict:
    error = ""
    for k in range(BAD_SEED_RETRIES):
        rng = random.Random(base + k)
        try:
            return {"seed": base + k, **build(rng, _pick(variables, rng))}
        except ValueError as e:
            error = str(e)
    raise ValueError(
        f"Không sinh được bộ tham số hợp lệ sau {BAD_SEED_RETRIES} lần ({error}): cần sửa miền giá trị của biến"
    )


def _pick(variables, rng: random.Random) -> dict:
    env: dict[str, int | float | str] = {}
    for v in variables:
        d = v.domain_spec
        if v.kind == "RANGE":
            steps = int((d["max"] - d["min"]) / d["step"] + 1e-9)
            env[v.name] = _tidy(d["min"] + d["step"] * rng.randint(0, steps))
        elif v.kind == "SET":
            env[v.name] = rng.choice(d["values"])
        else:
            env[v.name] = _tidy(solve(d["expr"], env))
    return env


def _build(alg, env: dict, rng: random.Random) -> dict:
    qtype = getattr(alg, "question_type", "NUMERIC")
    statement = fill(alg.latex_template, env)
    if qtype == "NUMERIC":
        return {"statement": statement, "choices": None, "answer": repr(solve(alg.solution_expr, env))}
    shown = [wrap_math(fill(o, env)) for o in alg.options]
    if len(set(shown)) < len(shown):
        raise ValueError("hai phương án trùng nhau")
    if qtype == "LOGIC":  # phương án đúng do quy tắc chọn, thêm tối đa 3 phương án sai từ tập đáp án
        right = shown[alg.options.index(run_rule(alg.logic_rule, env))]
        wrongs = [s for s in shown if s != right]
        rng.shuffle(wrongs)
        shown, correct = [right] + wrongs[:3], {0}
    else:
        correct = set(alg.correct)
    order = list(range(len(shown)))
    rng.shuffle(order)
    answer = ",".join(LETTERS[j] for j, i in enumerate(order) if i in correct)
    return {"statement": statement, "choices": [shown[i] for i in order], "answer": answer}


def normalize_choice(text: str, n: int) -> str:
    """'c, a' -> 'A,C'; ValueError nếu chọn chữ cái ngoài các phương án (không tính là một lượt nộp)."""
    picked = sorted({x.strip().upper() for x in text.split(",") if x.strip()})
    if not picked or any(p not in LETTERS[:n] for p in picked):
        raise ValueError(f"Chọn phương án trong {', '.join(LETTERS[:n])}")
    return ",".join(picked)


_FN_TEX = {"asin": r"\arcsin", "acos": r"\arccos", "atan": r"\arctan", "log": r"\ln", "ln": r"\ln",
           "abs": r"\operatorname{abs}"}


def render(template: str, params: dict) -> str:
    r"""Thế tham số vào mẫu LaTeX, giữ ngoặc: `\int_0^{a} x^{n}` -> `\int_0^{3} x^{2}`, `{f}(x)` -> `{\sin}(x)`."""

    def sub(m: re.Match) -> str:
        if m[1] not in params:
            return m[0]
        v = params[m[1]]
        if isinstance(v, str):  # biến hàm, ví dụ f thuộc {sin, cos}
            return "{" + _FN_TEX.get(v, "\\" + v) + "}"
        return "{" + (str(v) if isinstance(v, int) else format(v, ".10g")) + "}"

    return re.sub(r"\{([A-Za-z][A-Za-z0-9_]*)\}", sub, template)


# ---------------------------------------------------------------- Kế thừa đồ án 1: khối tính @...@
#
# Mẫu đề, phương án trắc nghiệm và đáp án của giảng viên được viết cú pháp Python/SymPy giữa hai dấu @,
# ví dụ @integrate(x**n, (x, 0, a))@. Đồ án 1 chạy eval() với __builtins__ rỗng, vẫn thoát được qua
# ().__class__...; ở đây cây ast chỉ được đi qua các nút và tên trong danh sách trắng.
# shortcut: không giới hạn thời gian tính (integrate có thể chậm); chỉ giảng viên viết khối @...@,
# nâng cấp lên chạy trong tiến trình con có timeout nếu mở cho sinh viên.

FREE_SYMBOLS = {s: sympy.Symbol(s) for s in ("x", "y", "z", "t", "n", "k", "u", "v")}
CALLS = {
    **FUNCTIONS,
    "root": sympy.root, "lim": sympy.limit, "limit": sympy.limit, "integrate": sympy.integrate,
    "diff": sympy.diff, "Sum": sympy.Sum, "Product": sympy.Product, "series": sympy.series,
    "simplify": sympy.simplify, "expand": sympy.expand, "factor": sympy.factor, "Abs": sympy.Abs,
    "factorial": sympy.factorial, "binomial": sympy.binomial, "Rational": sympy.Rational,
}
FUNCTION_NAMES = set(FUNCTIONS)  # giá trị được phép của biến hàm (SET gồm tên hàm)
COMPUTE_CONSTANTS = {**CONSTANTS, "e": sympy.E, "oo": sympy.oo}
METHODS = {"doit", "removeO", "simplify", "expand", "factor"}
MAX_EXPONENT = 1000
_OPS = {
    ast.Add: lambda a, b: a + b, ast.Sub: lambda a, b: a - b, ast.Mult: lambda a, b: a * b,
    ast.Div: lambda a, b: a / b, ast.Mod: lambda a, b: a % b, ast.Pow: None, ast.BitXor: None,
}
_CMP = {
    ast.Eq: lambda a, b: a == b, ast.NotEq: lambda a, b: a != b, ast.Lt: lambda a, b: a < b,
    ast.LtE: lambda a, b: a <= b, ast.Gt: lambda a, b: a > b, ast.GtE: lambda a, b: a >= b,
}
_ALLOWED = (
    ast.Expression, ast.Module, ast.Expr, ast.Constant, ast.Name, ast.Load, ast.Store, ast.Attribute, ast.Call,
    ast.BinOp, ast.UnaryOp, ast.USub, ast.UAdd, ast.Not, ast.Tuple, ast.Compare, ast.BoolOp, ast.And, ast.Or,
    ast.If, ast.Assign, ast.Pass, *_OPS, *_CMP,
)


def _value(v):
    """Tham số đã bốc -> giá trị SymPy chính xác (1/a với a = 3 ra 1/3, không ra 0.333333 như đồ án 1)."""
    if isinstance(v, str):
        return CALLS[v]
    return sympy.Integer(v) if isinstance(v, int) else sympy.Rational(repr(v))


def _plain(v):
    return v.__name__ if isinstance(v, type) else v  # biến hàm sympy.sin so được với chuỗi 'sin'


def _truth(v) -> bool:
    try:
        return bool(v)
    except TypeError:
        raise ValueError("Điều kiện không xác định đúng/sai") from None


def _eval(node, env: dict):
    if isinstance(node, ast.Constant) and type(node.value) in (int, float, str):
        v = node.value
        return v if isinstance(v, str) else sympy.Integer(v) if isinstance(v, int) else sympy.Rational(repr(v))
    if isinstance(node, ast.Name):
        for table in (env, CALLS, COMPUTE_CONSTANTS, FREE_SYMBOLS):
            if node.id in table:
                return table[node.id]
        raise ValueError(f"Tên không xác định: {node.id}")
    if isinstance(node, ast.Attribute):
        if isinstance(node.value, ast.Name) and node.value.id in ("sp", "sympy"):  # sp.integrate như đồ án 1
            return _eval(ast.Name(node.attr), {})
        if node.attr in METHODS:
            return getattr(_eval(node.value, env), node.attr)
        raise ValueError(f"Không cho phép thuộc tính .{node.attr}")
    if isinstance(node, ast.Call) and not node.keywords:
        return _eval(node.func, env)(*(_eval(a, env) for a in node.args))
    if isinstance(node, ast.BinOp) and type(node.op) in _OPS:
        a, b = _eval(node.left, env), _eval(node.right, env)
        if type(node.op) in (ast.Pow, ast.BitXor):
            if getattr(b, "is_Number", False) and abs(b) > MAX_EXPONENT:
                raise ValueError(f"Số mũ vượt {MAX_EXPONENT}")
            return a**b
        return _OPS[type(node.op)](a, b)
    if isinstance(node, ast.UnaryOp):
        v = _eval(node.operand, env)
        return not _truth(v) if isinstance(node.op, ast.Not) else -v if isinstance(node.op, ast.USub) else v
    if isinstance(node, ast.Tuple):
        return tuple(_eval(e, env) for e in node.elts)
    if isinstance(node, ast.Compare):
        left = _plain(_eval(node.left, env))
        for op, right_node in zip(node.ops, node.comparators):
            right = _plain(_eval(right_node, env))
            if not _truth(_CMP[type(op)](left, right)):
                return False
            left = right
        return True
    if isinstance(node, ast.BoolOp):
        values = (_truth(_eval(v, env)) for v in node.values)
        return all(values) if isinstance(node.op, ast.And) else any(values)
    raise ValueError(f"Không cho phép: {ast.unparse(node)[:40]}")


def _parse(code: str, mode: str = "eval") -> ast.AST:
    if len(code) > 2000:
        raise ValueError("Biểu thức dài quá 2000 ký tự")
    try:
        return ast.parse(code.strip(), mode=mode)
    except SyntaxError:
        raise ValueError(f"Sai cú pháp: {code.strip()[:40]}") from None


def check_code(code: str, defined: set[str], mode: str = "eval") -> ast.AST:
    """Kiểm tra tĩnh lúc giảng viên lưu đề (không tính gì): chỉ nút và tên trong danh sách trắng."""
    tree = _parse(code, mode)
    names = defined | set(CALLS) | set(COMPUTE_CONSTANTS) | set(FREE_SYMBOLS) | {"sp", "sympy", "correct_ans"}
    for node in ast.walk(tree):
        if not isinstance(node, _ALLOWED) or isinstance(node, ast.Call) and node.keywords:
            raise ValueError(f"Không cho phép: {type(node).__name__}")
        if isinstance(node, ast.Constant) and type(node.value) not in (int, float, str):
            raise ValueError(f"Không cho phép hằng {node.value!r}")
        if isinstance(node, ast.Name) and node.id not in names:
            raise ValueError(f"Tên không xác định: {node.id}")
        if isinstance(node, ast.Attribute) and node.attr not in METHODS | set(CALLS) | set(COMPUTE_CONSTANTS):
            raise ValueError(f"Không cho phép thuộc tính .{node.attr}")
    return tree


def check_template(text: str, defined: set[str]) -> None:
    for code in re.findall(r"@(.+?)@", text):
        check_code(code, defined)


def compute(code: str, params: dict):
    env = {k: _value(v) for k, v in params.items()}
    try:
        out = _eval(_parse(code).body, env)
    except ValueError:
        raise
    except Exception as e:  # lỗi bên trong SymPy (sai số tham số, không tích phân được...) là bad seed
        raise ValueError(f"Lỗi khi tính {code.strip()[:40]}: {e}") from None
    # Chia cho 0 ra zoo, 0/0 ra nan: in vào đề thành \tilde{\infty}; coi là bad seed để bốc lại
    if isinstance(out, sympy.Basic) and out.has(sympy.zoo, sympy.nan):
        raise ValueError(f"{code.strip()[:40]} không xác định với bộ tham số này")
    return out


def solve(code: str, params: dict) -> float:
    """Giá trị thực hữu hạn của biểu thức giảng viên (đáp án, biến FUNCTION); ValueError nếu không xác định."""
    v = compute(code, params)
    if not isinstance(v, sympy.Basic):
        raise ValueError(f"{code.strip()[:40]} không phải một số")
    v = sympy.N(v)
    if v.is_real is not True or v.is_finite is not True:
        raise ValueError("Biểu thức không có giá trị xác định")
    return float(v)


def run_rule(code: str, params: dict) -> str:
    """Quy tắc chọn đáp án của câu Trắc nghiệm Logic: if/elif/else gán correct_ans = '<phương án>'."""
    env = {k: _value(v) for k, v in params.items()}

    def run(stmts):
        for s in stmts:
            if isinstance(s, ast.If):
                run(s.body if _truth(_eval(s.test, env)) else s.orelse)
            elif isinstance(s, ast.Assign) and len(s.targets) == 1 and isinstance(s.targets[0], ast.Name):
                env[s.targets[0].id] = _eval(s.value, env)
            elif not isinstance(s, ast.Pass):
                raise ValueError("Quy tắc chỉ gồm if/elif/else và phép gán")

    try:
        run(_parse(code, "exec").body)
    except ValueError:
        raise
    except Exception as e:
        raise ValueError(f"Lỗi khi chạy quy tắc: {e}") from None
    if not isinstance(env.get("correct_ans"), str):
        raise ValueError("Quy tắc phải gán correct_ans = '<một phương án>'")
    return env["correct_ans"]


def rule_answers(code: str, defined: set[str]) -> set[str]:
    """Các chuỗi mà quy tắc có thể gán cho correct_ans (để kiểm tra chúng nằm trong tập đáp án)."""
    tree = check_code(code, defined, "exec")
    return {
        n.value.value for n in ast.walk(tree)
        if isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "correct_ans" for t in n.targets)
        and isinstance(n.value, ast.Constant) and isinstance(n.value.value, str)
    }


def _to_latex(result, code: str) -> str:
    if isinstance(result, type):  # @f@ với f là biến hàm
        return _FN_TEX.get(result.__name__, "\\" + result.__name__) + " "
    if isinstance(result, sympy.Basic):
        # series in theo lũy thừa tăng dần (1 + x + x^2/2) như giáo trình
        order = {"order": "rev-lex"} if "series" in code else {}
        return sympy.latex(result, ln_notation=True, inv_trig_style="full", **order)
    return str(result)


def fill(template: str, params: dict) -> str:
    """Mẫu -> LaTeX của riêng sinh viên: thế {tên}, tính các khối @...@, rồi dọn biểu thức."""
    if not template:
        return ""
    return tidy_latex(re.sub(r"@(.+?)@", lambda m: _to_latex(compute(m[1], params), m[1]), render(template, params)))


# ---------------------------------------------------------------- Kế thừa đồ án 1: dọn LaTeX sau khi thế số

_KEEP_CMD = r"(?:times|cdot|div|pm|mp|ge|geq|le|leq|ne|neq|lt|gt|approx|to|in|right|limits|quad|qquad|dots|ldots|cdots)"


def tidy_latex(s: str) -> str:
    r"""Bỏ phần thừa khi tham số bằng 1: 1x -> x, x^{1} -> x, 1^{n} -> 1, \frac{x}{1} -> x, 30.0 -> 30.

    Lỗi của bản đồ án 1 đã sửa: x_1^{2} không còn mất mũ, 1 \leq x không mất số 1, 21/13 không thành 213,
    -\frac{a+b}{1} giữ ngoặc, và bỏ quy tắc gộp (( )) làm lệch ngoặc.
    """
    def log_base(m):  # SymPy in log(x, 2) thành \frac{\ln x}{\ln 2}
        a, b = (g.replace(r"\left(", "").replace(r"\right)", "").strip().removeprefix("(").removesuffix(")")
                for g in (m[1], m[2]))
        return rf"\log_{{{b}}}\left({a}\right)"

    s = re.sub(r"\\frac\{\\ln\s*\{(.*?)\}\}\{\\ln\s*\{(.*?)\}\}", log_base, s)
    # Tạm cất cận \int_0^1, \sum_{n=1}^{1}: bước xóa mũ 1 bên dưới sẽ làm mất cận trên
    kept: list[str] = []

    def protect(m):
        kept.append(m[0])
        return f"\x00{len(kept) - 1}\x00"

    s = re.sub(r"\\(?:int|sum|prod)(?:\\limits)?_(?:\{[^}]*\}|[a-zA-Z0-9])\^(?:\{1\}|1)(?!\d)", protect, s)
    s = re.sub(r"(?<![\w.])1\^(?:\{[^}]+\}|[a-zA-Z0-9]+)", "1", s)  # 1^n -> 1 (không đụng x_1^2, 0.1^2)
    s = re.sub(r"\\left\(1\\right\)\^(?:\{[^}]+\}|[a-zA-Z0-9]+)", "1", s)
    s = re.sub(r"(?<![\w.^_{])1\s*(?:\\cdot|\*)\s*", "", s)  # 1 \cdot x -> x
    s = re.sub(r"\s*(?:\\cdot|\*)\s*1(?![\d.])", "", s)  # x \cdot 1 -> x
    # 1x -> x, {1}x -> x (ngoặc do thế {a} để lại)
    s = re.sub(rf"(^|[-+=({{\[<>/,\s]+)(?:1|\{{1\}})\s*(?!\\{_KEEP_CMD}\b)([a-zA-Z]|\\[a-zA-Z]+)", r"\1\2", s)

    def over_one(m):
        inner = m[1]
        return rf"\left({inner}\right)" if re.search(r"[+-]", inner[1:]) else inner

    s = re.sub(r"\\frac\{((?:[^{}]|\{[^{}]*\})*)\}\{1\}", over_one, s)
    s = re.sub(r"(?<![\d.])1/1(?![\d.])", "1", s)
    s = re.sub(r"\^\{1\}|\^1(?![\d.])", "", s)
    s = re.sub(r"\x00(\d+)\x00", lambda m: kept[int(m[1])], s)
    return re.sub(r"(\d)\.0+(?!\d)", r"\1", s)  # 30.0 -> 30


_VIET = re.compile(r"[áàãạảăắằẵặẳâấầẫậẩéèẽẹẻêếềễệểíìĩịỉóòõọỏôốồỗộổơớờỡợởúùũụủưứừữựửýỳỹỵỷđ]", re.IGNORECASE)


def wrap_math(text: str) -> str:
    r"""Phương án trắc nghiệm: chữ (tiếng Việt, câu nhiều từ) giữ nguyên; công thức bọc $...$ và thêm
    \displaystyle khi có phân số, tích phân, tổng để in to rõ (Auto-Wrap Math của đồ án 1)."""
    s = text.strip()
    if not s or _VIET.search(s) or re.search(r"(?<!\\)\b[a-zA-Z]{2,}\s+(?<!\\)\b[a-zA-Z]{2,}", s):
        return s
    if any(c in s for c in (r"\frac", r"\int", r"\sum")) and r"\displaystyle" not in s:
        if s.startswith("$") and s.endswith("$"):
            return rf"$\displaystyle {s[1:-1].strip()}$"
        return s.replace("$", r"$\displaystyle ", 1) if "$" in s else rf"$\displaystyle {s}$"
    return s if "$" in s else f"${s}$"


def is_correct(answer_text: str, correct: float, tolerance: float) -> bool:
    """ValueError nếu đáp án sai cú pháp hoặc không xác định (không tính là một lượt nộp)."""
    value = evaluate(parse_math(answer_text, set()), {})
    return abs(value - correct) <= tolerance * max(1.0, abs(correct))
