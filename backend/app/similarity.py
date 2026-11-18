"""Cảnh báo sao chép mã nguồn: so bài nộp mới với bài mới nhất của từng sinh viên khác cùng bài tập.

Mã được chuẩn hóa thành chuỗi token (bỏ chú thích, mọi tên biến/hàm thành V, số thành N, chuỗi thành S)
nên đổi tên biến, sửa chú thích hay đổi hằng số không che được việc chép. Độ giống là hệ số Dice trên
tập k-gram token (cùng ý tưởng với MOSS). Hệ thống chỉ cảnh báo; giảng viên quyết định có gian lận hay không.
"""

import keyword
import re
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import distinct_on, insert
from sqlalchemy.orm import Session

from app.models import SimilarityAlert, Submission

THRESHOLD = 0.8
K = 5
# shortcut: bài quá ngắn (vd. a+b) thì mọi bài đúng đều giống nhau; muốn chính xác hơn cần trừ mã mẫu của đề
MIN_TOKENS = 30

_C_KEYWORDS = set(
    "auto break case char const continue default do double else enum extern float for goto if int long register "
    "return short signed sizeof static struct switch typedef union unsigned void volatile while bool class "
    "namespace using template typename new delete public private protected this true false nullptr std".split()
)
_KEYWORDS = {"PYTHON": set(keyword.kwlist), "C": _C_KEYWORDS, "CPP": _C_KEYWORDS}
_COMMENT = {"PYTHON": r"\#[^\n]*", "C": r"//[^\n]*|/\*.*?\*/|^[ \t]*\#[^\n]*", "CPP": None}
_COMMENT["CPP"] = _COMMENT["C"]
_TOKEN = {
    lang: re.compile(
        rf"(?P<comment>{c})|(?P<str>\"(?:\\.|[^\"\\])*\"|'(?:\\.|[^'\\])*')|(?P<id>[A-Za-z_]\w*)"
        r"|(?P<num>\d[\w.]*)|(?P<op>\S)",
        re.S | re.M,
    )
    for lang, c in _COMMENT.items()
}


def tokens(source: str, language: str) -> list[str]:
    out = []
    for m in _TOKEN[language].finditer(source):
        kind, text = m.lastgroup, m.group()
        if kind == "comment":
            continue
        if kind == "id":
            out.append(text if text in _KEYWORDS[language] else "V")
        else:
            out.append({"str": "S", "num": "N"}.get(kind, text))
    return out


def fingerprint(source: str, language: str) -> set[tuple[str, ...]] | None:
    """Tập k-gram token; None nếu bài quá ngắn để so có ý nghĩa."""
    t = tokens(source, language)
    if len(t) < MIN_TOKENS:
        return None
    return {tuple(t[i : i + K]) for i in range(len(t) - K + 1)}


def similarity(a: set, b: set) -> float:
    return 2 * len(a & b) / (len(a) + len(b))


def check_submission(db: Session, s: Submission, now: datetime) -> None:
    """Ghi/cập nhật cảnh báo cho mọi cặp (s, bài mới nhất của sinh viên khác) có độ giống >= THRESHOLD."""
    mine = fingerprint(s.source_code, s.language)
    if mine is None:
        return
    # shortcut: đọc lại toàn bộ bài mới nhất mỗi lần nộp (O(số sinh viên)); lớp rất đông thì lưu sẵn fingerprint
    others = db.execute(
        select(Submission.id, Submission.student_id, Submission.source_code)
        .where(Submission.assignment_id == s.assignment_id, Submission.student_id != s.student_id,
               Submission.language == s.language)
        .order_by(Submission.student_id, Submission.attempt_no.desc())
        .ext(distinct_on(Submission.student_id))
    ).all()
    for other_id, other_student, source in others:
        theirs = fingerprint(source, s.language)
        if theirs is None:
            continue
        score = round(similarity(mine, theirs), 3)
        if score < THRESHOLD:
            continue
        (a_stu, a_sub), (b_stu, b_sub) = sorted([(s.student_id, s.id), (other_student, other_id)])
        stmt = insert(SimilarityAlert).values(
            assignment_id=s.assignment_id, student_a=a_stu, student_b=b_stu, sub_a_id=a_sub, sub_b_id=b_sub,
            similarity=score, created_at=now,
        )
        # Giữ bằng chứng mạnh nhất; cảnh báo giảng viên đã xử lý thì không động vào
        db.execute(stmt.on_conflict_do_update(
            index_elements=["assignment_id", "student_a", "student_b"],
            set_={"sub_a_id": a_sub, "sub_b_id": b_sub, "similarity": score, "created_at": now},
            where=(SimilarityAlert.status == "PENDING") & (SimilarityAlert.similarity < score),
        ))
