import pytest
import sympy

from app.algebra import parse_math

X = {"a", "n"}


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("a**(n+1)/(n+1)", sympy.Symbol("a") ** (sympy.Symbol("n") + 1) / (sympy.Symbol("n") + 1)),
        ("a^2", sympy.Symbol("a") ** 2),  # viết ^ như trên giấy
        ("sqrt(2)*pi", sympy.sqrt(2) * sympy.pi),
        ("-a + 3/2", -sympy.Symbol("a") + sympy.Rational(3, 2)),
        ("ln(E)", sympy.Integer(1)),
    ],
)
def test_parses_to_the_same_math(text, expected):
    assert sympy.simplify(parse_math(text, X) - expected) == 0


@pytest.mark.parametrize(
    "text",
    [
        "__import__('os').system('dir')",  # gọi hàm không có trong danh sách trắng
        "a.__class__",  # truy cập thuộc tính
        "b + 1",  # biến chưa khai báo
        "lambda: 1",
        "[a, n]",
        "'chuoi'",
        "sin(a, n)",  # sai số tham số
        "a +",  # sai cú pháp
        "a" * 501,  # quá dài
    ],
)
def test_rejects_anything_outside_the_whitelist(text):
    with pytest.raises(ValueError):
        parse_math(text, X)


def test_huge_power_is_not_evaluated():
    """evaluate=False: phân tích xong ngay, không tính 9^(9^9) (sẽ treo máy chủ)."""
    expr = parse_math("9**9**9", set())
    assert isinstance(expr, sympy.Pow)
