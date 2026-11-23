"""Phần kế thừa đồ án 1: khối tính @...@, dọn LaTeX (kèm các lỗi đã sửa), trắc nghiệm, Auto-Reroll."""

from types import SimpleNamespace as V

import pytest

from app.algebra import check_code, compute, fill, generate_instance, normalize_choice, run_rule, tidy_latex, wrap_math

A = V(name="a", kind="RANGE", domain_spec={"min": 1, "max": 5, "step": 1})


@pytest.mark.parametrize(
    ("template", "params", "expected"),
    [
        (r"\frac{e^{@a@x}-1}{x} \to @lim((exp(a*x)-1)/x, x, 0)@", {"a": 1}, r"\frac{e^{x}-1}{x} \to 1"),
        (r"\int_0^1 {a}x\,dx = @sp.integrate(a*x, (x, 0, 1))@", {"a": 1}, r"\int_0^1 x\,dx = \frac{1}{2}"),
        ("@series(exp(x), x, 0, 3).removeO()@", {}, r"1 + x + \frac{x^{2}}{2}"),  # lũy thừa tăng dần
        ("@log(x, 2)@", {}, r"\log_{2}\left(x\right)"),
        ("{f}(x) = @f(a*x)@", {"a": 2, "f": "sin"}, r"{\sin}(x) = \sin{\left(2 x \right)}"),
        ("@1/a@", {"a": 3}, r"\frac{1}{3}"),  # đồ án 1 in 0.333333333333333
    ],
)
def test_fill_computes_and_tidies(template, params, expected):
    assert fill(template, params) == expected


@pytest.mark.parametrize(
    ("raw", "tidy"),
    [
        ("1x + 1\\sin x", "x + \\sin x"),
        ("x^{1} + 1^{n}", "x + 1"),
        ("30.0 + 5.0x", "30 + 5x"),
        (r"\int_0^1 x\,dx", r"\int_0^1 x\,dx"),  # cận trên được tạm cất
        # lỗi của đồ án 1
        ("x_1^{2}", "x_1^{2}"),
        (r"1 \leq x", r"1 \leq x"),
        ("21/13", "21/13"),
        (r"-\frac{a+b}{1}", r"-\left(a+b\right)"),
        ("0.1^2", "0.1^2"),
    ],
)
def test_tidy_latex(raw, tidy):
    assert tidy_latex(raw) == tidy


def test_wrap_math():
    assert wrap_math(r"\frac{1}{2}") == r"$\displaystyle \frac{1}{2}$"
    assert wrap_math("Hội tụ") == "Hội tụ"
    assert wrap_math("x+1") == "$x+1$"


@pytest.mark.parametrize("code", ["().__class__", "__import__('os')", "open('f')", "lambda: 1", "[1]", "a if a else 1"])
def test_compute_rejects_escape(code):
    with pytest.raises(ValueError):
        check_code(code, {"a"})
    with pytest.raises(ValueError):
        compute(code, {"a": 1})


def test_huge_power_guarded():
    with pytest.raises(ValueError, match="Số mũ"):
        compute("9**9**9", {})


def test_mcq_rerolls_duplicate_options_and_tracks_correct_letter():
    """a = 1 làm a+1 và 2a trùng nhau: đề đó bị bốc lại; chữ cái đúng theo đúng thứ tự đã xáo."""
    alg = V(variables=[A], latex_template="@a@ + 1", question_type="SINGLE",
            options=["@a+1@", "@2*a@", "@a+3@"], correct=[0])
    for student in range(30):
        got = generate_instance(alg, 1, student)
        assert got["params"]["a"] != 1 and len(set(got["choices"])) == 3
        letter = got["answer"]
        assert got["choices"]["ABC".index(letter)] == f"${got['params']['a'] + 1}$"


def test_logic_rule_picks_answer_and_adds_wrong_ones():
    rule = "if a > 1:\n    correct_ans = 'Hội tụ'\nelse:\n    correct_ans = 'Phân kì'"
    assert run_rule(rule, {"a": 2}) == "Hội tụ" and run_rule(rule, {"a": 1}) == "Phân kì"
    alg = V(variables=[A], latex_template=r"\sum 1/n^{a}", question_type="LOGIC",
            options=["Hội tụ", "Phân kì", "Bán hội tụ", "Đan dấu", "Không xác định"], logic_rule=rule)
    got = generate_instance(alg, 1, 1)
    assert len(got["choices"]) == 4  # đúng + 3 sai như đồ án 1
    assert got["choices"]["ABCD".index(got["answer"])] == ("Hội tụ" if got["params"]["a"] > 1 else "Phân kì")


def test_normalize_choice():
    assert normalize_choice(" c, a ", 4) == "A,C"
    with pytest.raises(ValueError):
        normalize_choice("E", 4)
