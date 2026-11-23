"""AlgebraGrader: tính giá trị an toàn, sinh đề tái lập được, loại bad seed, so khớp với sai số."""

import time
from types import SimpleNamespace as V

import pytest

from app.algebra import evaluate, generate_instance, is_correct, parse_math, render

A = V(name="a", kind="RANGE", domain_spec={"min": 1, "max": 5, "step": 1})
N = V(name="n", kind="SET", domain_spec={"values": [1, 2, 3]})


def gen(variables, solution, aid, sid):
    got = generate_instance(V(variables=variables, solution_expr=solution, latex_template=""), aid, sid)
    return got["seed"], got["params"], float(got["answer"])


@pytest.mark.parametrize(
    "text",
    ["9**9**9**9", "exp(exp(exp(100)))", "10**10**10**10", "2*" * 200 + "1", "2**(2**64)"],
)
def test_huge_inputs_are_rejected_fast(text):
    """SymPy evalf treo > 5 s với các đầu vào này; bộ tính bằng float phải trả lời ngay."""
    started = time.monotonic()
    try:
        evaluate(parse_math(text, set()), {})
    except ValueError:
        pass
    assert time.monotonic() - started < 0.5


@pytest.mark.parametrize("text", ["1/0", "log(0)", "sqrt(-1)", "(-8)**(1/3)", "0**-1", "exp(1000)"])
def test_undefined_values_raise(text):
    with pytest.raises(ValueError):
        evaluate(parse_math(text, set()), {})


def test_instance_is_reproducible_and_in_domain():
    first = gen([A, N], "a**(n+1)/(n+1)", 7, 42)
    assert first == gen([A, N], "a**(n+1)/(n+1)", 7, 42)
    seed, params, answer = first
    assert params["a"] in range(1, 6) and params["n"] in (1, 2, 3)
    assert answer == pytest.approx(params["a"] ** (params["n"] + 1) / (params["n"] + 1))
    # sinh viên khác nhận đề khác (với xác suất rất cao trên 15 tổ hợp, kiểm tra trên nhiều sinh viên)
    assert len({tuple(gen([A, N], "a", 7, s)[1].items()) for s in range(30)}) > 1


def test_bad_seed_is_skipped():
    """1/(a-3): bộ tham số có a = 3 bị loại; mọi đề sinh ra đều xác định."""
    for student in range(40):
        _, params, _ = gen([A], "1/(a-3)", 1, student)
        assert params["a"] != 3


def test_function_variable_uses_previous_values():
    c = V(name="c", kind="FUNCTION", domain_spec={"expr": "a + 1/2"})
    _, params, answer = gen([A, c], "c*2", 1, 1)
    assert params["c"] == params["a"] + 0.5 and answer == 2 * params["c"]


def test_no_valid_seed_raises():
    zero = V(name="z", kind="SET", domain_spec={"values": [0]})
    with pytest.raises(ValueError, match="20 lần"):
        gen([zero], "1/z", 1, 1)


def test_render_substitutes_only_declared_names():
    assert render(r"\int_0^{a} x^{n}\,dx + \frac{1}{b}", {"a": 3, "n": 0.5}) == r"\int_0^{3} x^{0.5}\,dx + \frac{1}{b}"


def test_answer_matching_uses_relative_tolerance():
    assert is_correct("3/2", 1.5, 1e-6)
    assert is_correct("sqrt(2)*pi", 4.442882938158366, 1e-6)
    assert is_correct("1000001", 1e6, 1e-6)  # sai số tương đối 1e-6 trên số lớn
    assert not is_correct("1.6", 1.5, 1e-6)
    with pytest.raises(ValueError):
        is_correct("3/", 1.5, 1e-6)
