"""Phân tích biểu thức toán an toàn cho bài đại số động.

Không dùng eval hay sympy.parse_expr (bên trong cũng gọi eval): biểu thức được đọc thành
cây cú pháp Python (ast), chỉ cho phép các nút toán học trong danh sách trắng, rồi tự dựng
biểu thức SymPy với evaluate=False. Dùng cho đáp án của giảng viên (tuần 7) và đáp án của
sinh viên (AlgebraGrader, tuần 8).
"""

import ast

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
