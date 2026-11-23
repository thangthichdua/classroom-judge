from datetime import date, datetime, time
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, EmailStr, Field, model_validator

from app import formula
from app.algebra import FUNCTION_NAMES, LETTERS, RESERVED, check_code, check_template, rule_answers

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


# Giờ các tiết của trường: tiết 1-6 buổi sáng, 7-12 buổi chiều (hiển thị là chiều tiết 1-6)
PERIODS = {
    1: (time(6, 45), time(7, 30)), 2: (time(7, 30), time(8, 15)), 3: (time(8, 25), time(9, 10)),
    4: (time(9, 20), time(10, 5)), 5: (time(10, 15), time(11, 0)), 6: (time(11, 0), time(11, 45)),
    7: (time(12, 30), time(13, 15)), 8: (time(13, 15), time(14, 0)), 9: (time(14, 10), time(14, 55)),
    10: (time(15, 5), time(15, 50)), 11: (time(16, 0), time(16, 45)), 12: (time(16, 45), time(17, 30)),
}
# Phòng học dạng tòa-phòng, ví dụ D5-106
Room = Annotated[str, Field(pattern=r"^[A-Z0-9]{1,3}-[A-Z0-9]{1,5}$")]


class SlotIn(ORM):
    """Một buổi học: chọn theo tiết (period_from..period_to) hoặc theo giờ bắt đầu/kết thúc."""

    period_from: Annotated[int | None, Field(ge=1, le=12)] = None
    period_to: Annotated[int | None, Field(ge=1, le=12)] = None
    start_time: time | None = None
    end_time: time | None = None
    room: Room

    @model_validator(mode="after")
    def _slot(self):
        if (self.period_from is None) != (self.period_to is None):
            raise ValueError("Chọn cả tiết bắt đầu và tiết kết thúc")
        if self.period_from is not None:
            if self.period_from > self.period_to:
                raise ValueError("Tiết bắt đầu phải trước tiết kết thúc")
            if (self.period_from - 1) // 6 != (self.period_to - 1) // 6:
                raise ValueError("Một buổi không kéo dài từ sáng sang chiều")
            self.start_time, self.end_time = PERIODS[self.period_from][0], PERIODS[self.period_to][1]
        elif self.start_time is None or self.end_time is None:
            raise ValueError("Chọn tiết học hoặc giờ bắt đầu và kết thúc")
        if self.start_time >= self.end_time:
            raise ValueError("Giờ kết thúc phải sau giờ bắt đầu")
        return self


class ScheduleIn(SlotIn):
    weekday: Annotated[int, Field(ge=2, le=8)]  # 2 = thứ hai ... 8 = chủ nhật


class ScheduleOut(ScheduleIn):
    id: int


class MakeupIn(SlotIn):
    session_date: date
    replaces_date: date | None = None  # ngày buổi cố định được nghỉ và học bù bằng buổi này


class MakeupOut(MakeupIn):
    id: int


MaxScore = Annotated[Decimal, Field(gt=0, max_digits=6, decimal_places=2)]
GradeValue = Annotated[Decimal, Field(ge=0, max_digits=6, decimal_places=2)]
_TEN = Decimal(10)
QT_NAMES = {"TC", "BT", "DD", "GK", "CK"}  # công thức điểm quá trình dùng được các mục này
HP_NAMES = QT_NAMES | {"QT"}  # công thức điểm học phần dùng thêm điểm quá trình


class GradeMaxes(ORM):
    """Điểm tối đa từng mục: tích cực, bài tập, điểm danh, giữa kì, cuối kì, quá trình, học phần."""

    max_tc: MaxScore = _TEN
    max_bt: MaxScore = _TEN
    max_dd: MaxScore = _TEN
    max_gk: MaxScore = _TEN
    max_ck: MaxScore = _TEN
    max_qt: MaxScore = _TEN
    max_hp: MaxScore = _TEN


def check_formula(text: str, names: set[str]) -> str:
    tree = formula.parse(text, names)
    sample = {n: float(i + 1) for i, n in enumerate(sorted(names))}  # giá trị khác nhau để không vô tình chia 0
    if formula.evaluate(tree, sample) is None:
        raise ValueError("Công thức không tính được: kiểm tra số đối số của hàm và phép chia")
    return text.strip()


class SchemeIn(GradeMaxes):
    formula_qt: Annotated[str, Field(min_length=1, max_length=500)]
    formula_hp: Annotated[str, Field(min_length=1, max_length=500)]

    @model_validator(mode="after")
    def _formulas(self):
        try:
            self.formula_qt = check_formula(self.formula_qt, QT_NAMES)
        except ValueError as e:
            raise ValueError(f"Điểm quá trình: {e}") from None
        try:
            self.formula_hp = check_formula(self.formula_hp, HP_NAMES)
        except ValueError as e:
            raise ValueError(f"Điểm học phần: {e}") from None
        return self


class GradeIn(BaseModel):
    """Điểm nhập tay của một sinh viên; gửi null để xóa (điểm danh xóa thì về điểm tối đa)."""

    tc: GradeValue | None = None
    dd: GradeValue | None = None
    gk: GradeValue | None = None
    ck: GradeValue | None = None


class AttendanceCount(BaseModel):
    present: int = 0
    late: int = 0
    excused: int = 0
    absent: int = 0


class GradeRow(BaseModel):
    student_id: int
    mssv: str
    full_name: str
    tc: float | None
    bt: float | None  # tự tính từ điểm các bài tập đã giao
    dd: float  # chưa nhập thì là điểm tối đa
    gk: float | None
    ck: float | None
    qt: float | None  # theo công thức; None nếu công thức không tính được
    hp: float | None
    attendance: AttendanceCount


class GradesOut(BaseModel):
    scheme: SchemeIn
    sessions: int  # số buổi đã điểm danh
    rows: list[GradeRow]  # sinh viên chỉ thấy dòng của mình


AttendanceStatus = Literal["PRESENT", "LATE", "EXCUSED", "ABSENT"]


class AttendanceMark(BaseModel):
    student_id: int
    status: AttendanceStatus


class AttendanceIn(BaseModel):
    records: Annotated[list[AttendanceMark], Field(max_length=1000)]


class AttendanceRow(BaseModel):
    student_id: int
    mssv: str
    full_name: str
    status: AttendanceStatus


class AttendanceDayOut(BaseModel):
    date: date
    saved: bool  # False: chưa điểm danh ngày này, danh sách là mặc định "có mặt"
    records: list[AttendanceRow]


class AttendanceDaySummary(AttendanceCount):
    date: date


class ClassroomCreate(BaseModel):
    course_code: Annotated[str, Field(min_length=1, max_length=10)]
    class_code: Annotated[str, Field(pattern=r"^\d{6}$")]  # mã lớp phòng đào tạo cấp, ví dụ 147235
    course_name: Annotated[str, Field(min_length=1, max_length=150)]
    credits: Annotated[int, Field(ge=1, le=20)]
    name: Annotated[str, Field(min_length=1, max_length=100)]
    semester: Annotated[str, Field(pattern=r"^\d{5}$")]
    rounding_digits: Literal[1, 2] = 2
    schedules: Annotated[list[ScheduleIn], Field(min_length=1)]
    grade_max: GradeMaxes = GradeMaxes()  # điểm tối đa từng mục, sửa được sau


class SchedulesIn(BaseModel):
    schedules: Annotated[list[ScheduleIn], Field(min_length=1)]


class ClassroomUpdate(BaseModel):
    name: Annotated[str | None, Field(min_length=1, max_length=100)] = None
    status: Literal["ACTIVE", "ARCHIVED"] | None = None
    rounding_digits: Literal[1, 2] | None = None


class ClassroomOut(ORM):
    id: int
    course_code: str
    class_code: str
    name: str
    semester: str
    status: str
    rounding_digits: int
    lecturer_id: int
    course_name: str | None = None  # tên học phần, để nhóm lớp theo môn
    schedules: list[ScheduleOut]
    makeups: list[MakeupOut] = []
    join_code: str | None = None  # chỉ trả cho giảng viên phụ trách


class PostIn(BaseModel):
    """Bài đăng bảng tin; parent_id = id bài đăng gốc khi trả lời (trả lời không có tiêu đề)."""

    title: Annotated[str | None, Field(max_length=200)] = None
    content: Annotated[str, Field(min_length=1, max_length=5000)]
    parent_id: int | None = None

    @model_validator(mode="after")
    def _clean(self):
        self.title = (self.title or "").strip() or None
        self.content = self.content.strip()
        if not self.content:
            raise ValueError("Nội dung không được để trống")
        if self.parent_id is not None and self.title:
            raise ValueError("Trả lời không có tiêu đề")
        return self


class PostOut(BaseModel):
    id: int
    title: str | None
    content: str
    created_at: datetime
    author_id: int
    author_name: str
    author_role: str
    can_delete: bool
    replies: list["PostOut"] = []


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


def check_variables(variables: list[VariableIn]) -> set[str]:
    """Miền giá trị từng biến; trả về tập tên biến đã khai báo."""
    defined: set[str] = set()
    for v in variables:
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
            # Số, hoặc tên hàm cho biến hàm như đồ án 1: f thuộc {sin, cos}
            if set(d) != {"values"} or not values or not all(_number(x) or x in FUNCTION_NAMES for x in values):
                raise ValueError(f"Biến {v.name}: SET cần danh sách số (hoặc tên hàm như sin, cos) không rỗng")
        else:  # FUNCTION: tính từ các biến khai báo trước nó, ví dụ c = a + b
            if set(d) != {"expr"} or not isinstance(d["expr"], str):
                raise ValueError(f"Biến {v.name}: FUNCTION cần chuỗi 'expr'")
            try:
                check_code(d["expr"], defined)
            except ValueError as e:
                raise ValueError(f"Biến {v.name}: {e}") from None
        defined.add(v.name)
    return defined


QuestionType = Literal["NUMERIC", "SINGLE", "MULTIPLE", "LOGIC"]


class AlgebraSpec(BaseModel):
    """NUMERIC: điền số; SINGLE / MULTIPLE: trắc nghiệm một / nhiều đáp án; LOGIC: quy tắc if/else chọn đáp án
    từ tập phương án (các loại câu hỏi của đồ án 1). Mẫu đề và phương án có thể chứa khối tính @...@."""

    latex_template: Str
    question_type: QuestionType = "NUMERIC"
    solution_expr: str = ""  # bắt buộc với NUMERIC
    tolerance: Annotated[float, Field(gt=0)] = 1e-6
    max_attempts: Annotated[int, Field(ge=1, le=100)] = 3
    variables: Annotated[list[VariableIn], Field(min_length=1)]
    options: list[Annotated[str, Field(min_length=1, max_length=500)]] = []  # LOGIC: tập đáp án khả thi
    correct: list[int] = []  # chỉ số phương án đúng (SINGLE, MULTIPLE)
    logic_rule: Annotated[str, Field(max_length=2000)] = ""
    columns: Literal[1, 2, 4] = 1  # trình bày phương án: 1, 2 hoặc 4 cột

    @model_validator(mode="after")
    def _check_math(self):
        """Đáp án và miền giá trị phải dùng được để sinh đề; lỗi thì báo ngay lúc giao bài."""
        defined = check_variables(self.variables)
        try:
            check_template(self.latex_template, defined)
            for o in self.options:
                check_template(o, defined)
            if self.question_type == "NUMERIC":
                check_code(self.solution_expr, defined)
        except ValueError as e:
            raise ValueError(f"Mẫu đề / đáp án: {e}") from None
        if self.question_type == "NUMERIC":
            return self
        n = len(self.options)
        if not 2 <= n <= len(LETTERS) or len(set(self.options)) < n:
            raise ValueError(f"Trắc nghiệm cần 2 đến {len(LETTERS)} phương án khác nhau")
        if self.question_type == "LOGIC":
            try:
                answers = rule_answers(self.logic_rule, defined)
            except ValueError as e:
                raise ValueError(f"Quy tắc chọn đáp án: {e}") from None
            if not answers or not answers <= set(self.options):
                raise ValueError("Quy tắc phải gán correct_ans bằng đúng một phương án trong tập đáp án")
            return self
        if not self.correct or len(set(self.correct)) < len(self.correct) or not all(0 <= i < n for i in self.correct):
            raise ValueError("Chọn phương án đúng trong danh sách")
        if self.question_type == "SINGLE" and len(self.correct) != 1:
            raise ValueError("Trắc nghiệm một đáp án cần đúng một phương án đúng")
        return self


MAX_TEST_CHARS = 1_000_000  # test soạn tay trên giao diện; test lớn hơn thì tải tệp .in/.out


class TestIn(BaseModel):
    """Một test soạn ngay lúc giao bài (hoặc lưu trong ngân hàng đề)."""

    __test__ = False
    input: Annotated[str, Field(max_length=MAX_TEST_CHARS)]
    output: Annotated[str, Field(max_length=MAX_TEST_CHARS)]
    weight: Annotated[Decimal, Field(gt=0, max_digits=5, decimal_places=2)] = Decimal(1)
    is_sample: bool = False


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
    tests: Annotated[list[TestIn], Field(max_length=100)] = []  # bài CODING: test soạn sẵn lúc giao
    algebra: AlgebraSpec | None = None

    @model_validator(mode="after")
    def _consistent(self):
        if self.tests and self.type != "CODING":
            raise ValueError("Chỉ bài CODING có test")
        if self.due_at and self.close_at and self.due_at > self.close_at:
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


class GroupItem(AssignmentCreate):
    """Một bài trong assignment: hạn nộp/hạn đóng lấy theo assignment."""

    due_at: AwareDatetime | None = None
    close_at: AwareDatetime | None = None


class GroupCreate(BaseModel):
    """Assignment kiểu Teams: nhiều bài (Toán, lập trình, nộp tệp), tổng điểm chia cho từng bài."""

    title: Annotated[str, Field(min_length=1, max_length=200)]
    description: str = ""
    total_score: Annotated[Decimal, Field(gt=0, max_digits=6, decimal_places=2)]
    due_at: AwareDatetime
    close_at: AwareDatetime
    items: Annotated[list[GroupItem], Field(min_length=1, max_length=50)]

    @model_validator(mode="after")
    def _consistent(self):
        if self.due_at > self.close_at:
            raise ValueError("Hạn nộp phải trước hoặc bằng hạn đóng")
        parts = sum(i.max_score for i in self.items)
        if parts != self.total_score:
            raise ValueError(f"Tổng điểm các bài ({parts:g}) phải bằng tổng điểm của assignment ({self.total_score:g})")
        return self


class GroupUpdate(BaseModel):
    title: Annotated[str | None, Field(min_length=1, max_length=200)] = None
    description: str | None = None
    due_at: AwareDatetime | None = None
    close_at: AwareDatetime | None = None


class AssignmentUpdate(BaseModel):
    title: Annotated[str | None, Field(min_length=1, max_length=200)] = None
    description: str | None = None
    max_score: Annotated[Decimal | None, Field(gt=0, max_digits=5, decimal_places=2)] = None
    due_at: AwareDatetime | None = None
    close_at: AwareDatetime | None = None
    coding: CodingSpec | None = None  # thay toàn bộ cấu hình chấm, chỉ với bài CODING
    algebra: AlgebraSpec | None = None  # thay toàn bộ biến và đáp án, chỉ với bài ALGEBRA


class FileOut(ORM):
    id: int
    original_name: str
    mime_type: str
    size_bytes: int


class CodingOut(ORM):
    time_limit_ms: int
    memory_limit_kb: int
    languages: list[str]


class AlgebraOut(ORM):
    latex_template: str
    question_type: str
    tolerance: float
    max_attempts: int
    columns: int
    variables: list[VariableIn]
    # chỉ trả cho giảng viên
    solution_expr: str | None = None
    options: list[str] | None = None
    correct: list[int] | None = None
    logic_rule: str | None = None


class AssignmentOut(ORM):
    id: int
    classroom_id: int
    group_id: int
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
    files: list[FileOut] = []  # tệp đề đính kèm
    business_status: str | None = None  # trạng thái nộp bài của sinh viên đang xem


class GroupOut(BaseModel):
    id: int
    classroom_id: int
    title: str
    description: str
    due_at: datetime
    close_at: datetime
    total_score: Decimal  # tổng điểm các bài con người xem thấy được
    items: list[AssignmentOut]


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
    files: list[FileOut] = []  # bài nộp tệp


class GradebookAssignment(BaseModel):
    id: int
    title: str
    type: str
    max_score: Decimal
    due_at: datetime


class GradebookStudent(BaseModel):
    student_id: int
    mssv: str
    full_name: str


class GradebookCell(BaseModel):
    assignment_id: int
    student_id: int
    business_status: str
    score: Decimal | None  # final_score của giảng viên nếu có, không thì điểm lần nộp được tính
    verdict: str | None


class GradebookOut(BaseModel):
    """Sổ điểm của lớp cho màn hình thống kê (tuần 10); phân bố và tỷ lệ do giao diện tự tính."""

    assignments: list[GradebookAssignment]
    students: list[GradebookStudent]
    cells: list[GradebookCell]
    verdicts: dict[str, int]  # số lần nộp theo phán quyết, mọi bài của lớp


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
    question_type: str
    choices: list[str] | None = None  # phương án đã xáo theo seed, sinh viên nộp chữ cái A, B...
    columns: int = 1


class TemplateDraft(BaseModel):
    """Mẫu đề đang soạn (có thể gõ dở): chỉ cần biến hợp lệ để xem trước, chưa cần đáp án."""

    latex_template: Annotated[str, Field(max_length=5000)] = ""
    variables: list[VariableIn] = []
    options: list[Annotated[str, Field(max_length=500)]] = []

    @model_validator(mode="after")
    def _check(self):
        defined = check_variables(self.variables)
        for t in (self.latex_template, *self.options):
            check_template(t, defined)
        return self


class TemplatePreviewOut(BaseModel):
    statement: str
    choices: list[str]
    params: dict


class AlgebraPreviewOut(BaseModel):
    """Bốc thử một đề (Preview của đồ án 1) và quét nhiều seed để báo trước đề hay bị bốc lại (bad seed)."""

    statement: str
    choices: list[str] | None
    answer: str
    params: dict
    sampled: int  # số seed đã quét
    rerolled: int  # số seed phải bốc lại ít nhất một lần
    failed: int  # số seed hết K lần vẫn không sinh được đề
    error: str | None = None


class TestCaseOut(BaseModel):
    id: int
    ordinal: int
    weight: Decimal
    is_sample: bool
    input_bytes: int
    output_bytes: int


# ---------------------------------------------------------------- Ngân hàng đề


class CourseOut(BaseModel):
    code: str
    name: str


class TopicIn(BaseModel):
    course_code: Annotated[str, Field(min_length=1, max_length=10)]
    name: Annotated[str, Field(min_length=1, max_length=100)]


class TopicRename(BaseModel):
    name: Annotated[str, Field(min_length=1, max_length=100)]


class TopicOut(ORM):
    id: int
    course_code: str
    name: str


class BankQuestionIn(BaseModel):
    course_code: Annotated[str, Field(min_length=1, max_length=10)]
    topic_id: int | None = None
    difficulty: Annotated[int, Field(ge=1, le=5)]
    type: Literal["CODING", "ALGEBRA"]
    title: Annotated[str, Field(min_length=1, max_length=200)]
    description: str = ""
    coding: CodingSpec | None = None
    tests: Annotated[list[TestIn], Field(max_length=100)] = []
    algebra: AlgebraSpec | None = None

    @model_validator(mode="after")
    def _consistent(self):
        if (self.type == "CODING") != (self.coding is not None) or (self.type == "ALGEBRA") != (self.algebra is not None):
            raise ValueError("Câu hỏi CODING cần cấu hình coding, câu hỏi ALGEBRA cần cấu hình algebra")
        if self.tests and self.type != "CODING":
            raise ValueError("Chỉ câu hỏi CODING có test")
        return self


class BankQuestionOut(BankQuestionIn):
    id: int
    created_at: datetime
