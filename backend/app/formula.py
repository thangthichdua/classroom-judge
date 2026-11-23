"""Công thức tính điểm kiểu Excel do giảng viên nhập, ví dụ `=ROUND(0,3*QT + 0,7*CK; 1)`.

Biến là mã mục điểm (TC, BT, DD, GK, CK, QT), không phân biệt hoa thường. Hàm: ROUND, ROUNDUP, ROUNDDOWN,
MIN, MAX, SUM, AVERAGE, ABS, IF, AND, OR. Toán tử + - * / ^, so sánh = <> < <= > >=.
Ngăn đối số bằng ";" như Excel tiếng Việt, hoặc "," nếu số thập phân dùng dấu chấm.
Không dùng eval: phân tích bằng ast rồi tự tính trên một danh sách nút được phép.
"""

import ast
import math
import re
from decimal import ROUND_DOWN, ROUND_HALF_UP, ROUND_UP, Decimal


class FormulaError(ValueError):
    pass


def _round(x, n=0, mode=ROUND_HALF_UP):
    # Excel làm tròn nửa lên xa số 0 (round của Python là làm tròn về số chẵn)
    n = int(n)
    if not -10 <= n <= 10:
        raise FormulaError("Số chữ số làm tròn phải từ -10 đến 10")
    return float(Decimal(repr(float(x))).quantize(Decimal(1).scaleb(-n), rounding=mode))


def _if(cond, a, b=0):
    return a if cond else b


FUNCTIONS = {
    "ROUND": _round,
    "ROUNDUP": lambda x, n=0: _round(x, n, ROUND_UP),
    "ROUNDDOWN": lambda x, n=0: _round(x, n, ROUND_DOWN),
    "MIN": min,
    "MAX": max,
    "SUM": lambda *a: sum(a),
    "AVERAGE": lambda *a: sum(a) / len(a),
    "ABS": abs,
    "IF": _if,
    "AND": lambda *a: all(a),
    "OR": lambda *a: any(a),
}
_BIN = {ast.Add: lambda a, b: a + b, ast.Sub: lambda a, b: a - b, ast.Mult: lambda a, b: a * b,
        ast.Div: lambda a, b: a / b, ast.Pow: lambda a, b: a ** b}
_CMP = {ast.Eq: lambda a, b: a == b, ast.NotEq: lambda a, b: a != b, ast.Lt: lambda a, b: a < b,
        ast.LtE: lambda a, b: a <= b, ast.Gt: lambda a, b: a > b, ast.GtE: lambda a, b: a >= b}


def _normalize(text: str) -> str:
    s = text.strip()
    if s.startswith("="):
        s = s[1:]
    if not s:
        raise FormulaError("Công thức đang trống")
    if len(s) > 500:
        raise FormulaError("Công thức quá dài (tối đa 500 ký tự)")
    if ";" in s:  # kiểu Excel tiếng Việt: ";" ngăn đối số, "," là dấu thập phân
        s = re.sub(r"(?<=\d),(?=\d)", ".", s).replace(";", ",")
    s = s.replace("<>", "!=").replace("^", "**")
    return re.sub(r"(?<![<>!=])=(?!=)", "==", s)  # "=" đơn của Excel là so sánh bằng


def parse(text: str, names: set[str]) -> ast.Expression:
    """Kiểm tra công thức; lỗi thì FormulaError với thông báo đọc được."""
    try:
        tree = ast.parse(_normalize(text), mode="eval")
    except SyntaxError:
        raise FormulaError("Công thức sai cú pháp: kiểm tra ngoặc, dấu ; và toán tử") from None
    callees = {id(n.func) for n in ast.walk(tree) if isinstance(n, ast.Call)}  # tên hàm, kiểm tra ở nhánh Call
    for node in ast.walk(tree):
        if isinstance(node, ast.Name):
            if id(node) not in callees and node.id.upper() not in names:
                raise FormulaError(f"Không có mục điểm {node.id}; dùng được: {', '.join(sorted(names))}")
        elif isinstance(node, ast.Call):
            if not isinstance(node.func, ast.Name) or node.func.id.upper() not in FUNCTIONS or node.keywords:
                raise FormulaError(f"Không hỗ trợ hàm {ast.unparse(node.func)}; dùng được: {', '.join(FUNCTIONS)}")
        elif isinstance(node, ast.Constant):
            if not isinstance(node.value, (int, float)) or isinstance(node.value, bool):
                raise FormulaError("Công thức chỉ dùng số, mục điểm và hàm")
        elif not isinstance(node, (ast.Expression, ast.BinOp, ast.UnaryOp, ast.Compare, ast.Load, ast.USub, ast.UAdd,
                                   *_BIN, *_CMP)):
            raise FormulaError("Công thức chỉ dùng số, mục điểm, hàm và các phép + - * / ^ so sánh")
    return tree


def evaluate(tree: ast.Expression, values: dict[str, float]) -> float | None:
    """Giá trị công thức; None nếu không tính được (chia cho 0, số quá lớn...)."""

    def ev(n):
        if isinstance(n, ast.Expression):
            return ev(n.body)
        if isinstance(n, ast.Constant):
            return n.value
        if isinstance(n, ast.Name):
            return values[n.id.upper()]
        if isinstance(n, ast.UnaryOp):
            return -ev(n.operand) if isinstance(n.op, ast.USub) else ev(n.operand)
        if isinstance(n, ast.BinOp):
            a, b = ev(n.left), ev(n.right)
            if isinstance(n.op, ast.Pow) and abs(b) > 100:
                raise OverflowError
            return _BIN[type(n.op)](a, b)
        if isinstance(n, ast.Compare):
            left = ev(n.left)
            for op, right in zip(n.ops, n.comparators):
                r = ev(right)
                if not _CMP[type(op)](left, r):
                    return False
                left = r
            return True
        return FUNCTIONS[n.func.id.upper()](*(ev(a) for a in n.args))

    try:
        v = float(ev(tree))
    except (ZeroDivisionError, OverflowError, TypeError, ValueError, FormulaError):
        return None
    return v if math.isfinite(v) else None
