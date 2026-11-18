from datetime import datetime
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, EmailStr, Field, model_validator

from app.algebra import RESERVED, parse_math

Str = Annotated[str, Field(min_length=1)]


class ORM(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# ---------------------------------------------------------------- Xác thực


class StudentRegister(BaseModel):
    full_name: Annotated[str, Field(min_length=1, max_length=100)]
    email: EmailStr
    password: Annotated[str, Field(min_length=8, max_length=128)]
    mssv: Annotated[str, Field(pattern=r"^\d{8,10}$")]
    admin_class: Annotated[str | None, Field(max_length=20)] = None


class Login(BaseModel):
    email: EmailStr
    password: str


class TokenOut(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"


class UserOut(ORM):
    id: int
    full_name: str
    email: str
    role: str


# ---------------------------------------------------------------- Lớp học


class ScheduleIn(ORM):
    weekday: Annotated[int, Field(ge=2, le=8)]
    period_from: Annotated[int, Field(ge=1, le=15)]
    period_to: Annotated[int, Field(ge=1, le=15)]
    room: Annotated[str, Field(min_length=1, max_length=20)]

    @model_validator(mode="after")
    def _order(self):
        if self.period_from > self.period_to:
            raise ValueError("period_from phải nhỏ hơn hoặc bằng period_to")
        return self


class ClassroomCreate(BaseModel):
    course_code: Annotated[str, Field(min_length=1, max_length=10)]
    course_name: Annotated[str, Field(min_length=1, max_length=150)]
    credits: Annotated[int, Field(ge=1, le=20)]
    name: Annotated[str, Field(min_length=1, max_length=100)]
    semester: Annotated[str, Field(pattern=r"^\d{5}$")]
    rounding_digits: Literal[1, 2] = 2
    schedules: list[ScheduleIn] = []


class ClassroomUpdate(BaseModel):
    name: Annotated[str | None, Field(min_length=1, max_length=100)] = None
    status: Literal["ACTIVE", "ARCHIVED"] | None = None
    rounding_digits: Literal[1, 2] | None = None


class ClassroomOut(ORM):
    id: int
    course_code: str
    name: str
    semester: str
    status: str
    rounding_digits: int
    lecturer_id: int
    schedules: list[ScheduleIn]
    join_code: str | None = None  # chỉ trả cho giảng viên phụ trách


class JoinIn(BaseModel):
    join_code: Annotated[str, Field(min_length=8, max_length=8)]


class RosterOut(BaseModel):
    student_id: int
    mssv: str
    full_name: str
    email: str
    joined_at: datetime
    status: str


# ---------------------------------------------------------------- Bài tập

Language = Literal["C", "CPP", "PYTHON"]


class CodingSpec(BaseModel):
    time_limit_ms: Annotated[int, Field(ge=100, le=10000)]
    memory_limit_kb: Annotated[int, Field(ge=16384, le=1048576)]
    languages: Annotated[list[Language], Field(min_length=1)]


class VariableIn(ORM):
    name: Annotated[str, Field(pattern=r"^[A-Za-z][A-Za-z0-9_]{0,19}$")]
    kind: Literal["RANGE", "SET", "FUNCTION"]
    domain_spec: dict


def _number(x) -> bool:
    return type(x) in (int, float)


class AlgebraSpec(BaseModel):
    latex_template: Str
    solution_expr: Str
    tolerance: Annotated[float, Field(gt=0)] = 1e-6
    max_attempts: Annotated[int, Field(ge=1, le=100)] = 3
    variables: Annotated[list[VariableIn], Field(min_length=1)]

    @model_validator(mode="after")
    def _check_math(self):
        """Đáp án và miền giá trị phải dùng được để sinh đề; lỗi thì báo ngay lúc giao bài."""
        defined: set[str] = set()
        for v in self.variables:
            if v.name in defined or v.name in RESERVED:
                raise ValueError(f"Tên biến '{v.name}' bị trùng hoặc trùng tên hàm/hằng số")
            d = v.domain_spec
            if v.kind == "RANGE":
                if set(d) != {"min", "max", "step"} or not all(map(_number, d.values())):
                    raise ValueError(f"Biến {v.name}: RANGE cần đúng ba số min, max, step")
                if d["min"] > d["max"] or d["step"] <= 0:
                    raise ValueError(f"Biến {v.name}: cần min <= max và step > 0")
            elif v.kind == "SET":
                values = d.get("values")
                if set(d) != {"values"} or not values or not all(map(_number, values)):
                    raise ValueError(f"Biến {v.name}: SET cần danh sách số 'values' không rỗng")
            else:  # FUNCTION: tính từ các biến khai báo trước nó, ví dụ c = a + b
                if set(d) != {"expr"} or not isinstance(d["expr"], str):
                    raise ValueError(f"Biến {v.name}: FUNCTION cần chuỗi 'expr'")
                try:
                    parse_math(d["expr"], defined)
                except ValueError as e:
                    raise ValueError(f"Biến {v.name}: {e}") from None
            defined.add(v.name)
        try:
            parse_math(self.solution_expr, defined)
        except ValueError as e:
            raise ValueError(f"Biểu thức đáp án: {e}") from None
        return self


class AssignmentCreate(BaseModel):
    title: Annotated[str, Field(min_length=1, max_length=200)]
    description: str = ""
    type: Literal["REGULAR", "CODING", "ALGEBRA"]
    max_score: Annotated[Decimal, Field(gt=0, max_digits=5, decimal_places=2)]
    due_at: AwareDatetime
    close_at: AwareDatetime
    is_makeup: bool = False
    audience: Literal["ALL", "SELECTED"] = "ALL"
    student_ids: list[int] = []  # bắt buộc khi audience = SELECTED
    score_policy: Literal["BEST", "LAST"] = "BEST"
    grade_column_id: int | None = None
    coding: CodingSpec | None = None
    algebra: AlgebraSpec | None = None

    @model_validator(mode="after")
    def _consistent(self):
        if self.due_at > self.close_at:
            raise ValueError("due_at phải trước hoặc bằng close_at")
        if (self.type == "CODING") != (self.coding is not None):
            raise ValueError("Trường coding bắt buộc với bài CODING và chỉ dùng cho bài CODING")
        if (self.type == "ALGEBRA") != (self.algebra is not None):
            raise ValueError("Trường algebra bắt buộc với bài ALGEBRA và chỉ dùng cho bài ALGEBRA")
        if self.audience == "SELECTED" and not self.student_ids:
            raise ValueError("Giao cho một nhóm sinh viên thì phải có student_ids")
        if self.audience == "ALL" and self.student_ids:
            raise ValueError("student_ids chỉ dùng khi audience = SELECTED")
        return self


class AssignmentUpdate(BaseModel):
    title: Annotated[str | None, Field(min_length=1, max_length=200)] = None
    description: str | None = None
    max_score: Annotated[Decimal | None, Field(gt=0, max_digits=5, decimal_places=2)] = None
    due_at: AwareDatetime | None = None
    close_at: AwareDatetime | None = None
    coding: CodingSpec | None = None  # thay toàn bộ cấu hình chấm, chỉ với bài CODING
    algebra: AlgebraSpec | None = None  # thay toàn bộ biến và đáp án, chỉ với bài ALGEBRA


class CodingOut(ORM):
    time_limit_ms: int
    memory_limit_kb: int
    languages: list[str]


class AlgebraOut(ORM):
    latex_template: str
    tolerance: float
    max_attempts: int
    variables: list[VariableIn]
    solution_expr: str | None = None  # chỉ trả cho giảng viên


class AssignmentOut(ORM):
    id: int
    classroom_id: int
    title: str
    description: str
    type: str
    max_score: Decimal
    due_at: datetime
    close_at: datetime
    is_makeup: bool
    audience: str
    score_policy: str
    grade_column_id: int | None
    coding: CodingOut | None = None
    algebra: AlgebraOut | None = None
    business_status: str | None = None  # trạng thái nộp bài của sinh viên đang xem


# ---------------------------------------------------------------- Bài nộp, test case (tuần 8)


class SubmissionCreate(BaseModel):
    assignment_id: int
    language: Language | None = None  # bài CODING
    source_code: str | None = None  # bài CODING, tối đa 64 KB (kiểm tra theo byte UTF-8)
    answer_text: Annotated[str | None, Field(max_length=500)] = None  # bài ALGEBRA


class TestResultOut(BaseModel):
    ordinal: int
    verdict: str
    time_ms: int
    memory_kb: int


class SubmissionOut(ORM):
    id: int
    assignment_id: int
    student_id: int
    attempt_no: int
    submitted_at: datetime
    judge_status: str | None
    verdict: str | None
    auto_score: Decimal | None
    language: str | None
    source_code: str | None = None
    answer_text: str | None = None
    judge_message: str | None = None
    tests: list[TestResultOut] = []
    attempts_left: int | None = None  # bài ALGEBRA


class SimilarityStudent(BaseModel):
    student_id: int
    mssv: str
    full_name: str
    submission_id: int


class SimilarityAlertOut(BaseModel):
    id: int
    assignment_id: int
    similarity: Decimal  # 0..1
    status: str
    students: list[SimilarityStudent]  # hai sinh viên; xem mã qua GET /submissions/{submission_id}
    note: str | None
    reviewed_at: datetime | None
    created_at: datetime


class SimilarityReview(BaseModel):
    """Quyết định cuối cùng của giảng viên; scores (tùy chọn) ghi điểm cuối cho từng sinh viên trong cặp."""

    status: Literal["CONFIRMED", "DISMISSED"]
    note: Annotated[str | None, Field(max_length=2000)] = None
    scores: dict[int, Annotated[Decimal, Field(ge=0, max_digits=5, decimal_places=2)]] = {}


class AlgebraProblemOut(BaseModel):
    statement: str  # mẫu LaTeX đã thế tham số của riêng sinh viên
    attempts_left: int
    solved: bool


class TestCaseOut(BaseModel):
    id: int
    ordinal: int
    weight: Decimal
    is_sample: bool
    input_bytes: int
    output_bytes: int
