"""bảng điểm lớp: điểm tối đa từng mục, công thức kiểu Excel, điểm nhập tay

Revision ID: 0010
Revises: 0009
grade_schemes (một dòng mỗi lớp) và student_grades (tích cực, điểm danh, giữa kì, cuối kì nhập tay).
Điểm danh dùng lại attendance_sessions/attendance_records của thiết kế tuần 5.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = '0010'
down_revision: Union[str, Sequence[str], None] = '0009'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

ITEMS = ("tc", "bt", "dd", "gk", "ck", "qt", "hp")


def upgrade() -> None:
    op.create_table(
        'grade_schemes',
        sa.Column('classroom_id', sa.BigInteger(), nullable=False),
        *(sa.Column(f'max_{k}', sa.Numeric(6, 2), server_default='10', nullable=False) for k in ITEMS),
        sa.Column('formula_qt', sa.Text(), server_default='=ROUND((TC + BT + DD + GK) / 4; 1)', nullable=False),
        sa.Column('formula_hp', sa.Text(), server_default='=ROUND(0,3*QT + 0,7*CK; 1)', nullable=False),
        *(sa.CheckConstraint(f'max_{k} > 0', name=op.f(f'ck_grade_schemes_max_{k}')) for k in ITEMS),
        sa.ForeignKeyConstraint(['classroom_id'], ['classrooms.id'], name=op.f('fk_grade_schemes_classroom_id_classrooms'), ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('classroom_id', name=op.f('pk_grade_schemes')),
    )
    op.execute("INSERT INTO grade_schemes (classroom_id) SELECT id FROM classrooms")
    op.create_table(
        'student_grades',
        sa.Column('classroom_id', sa.BigInteger(), nullable=False),
        sa.Column('student_id', sa.BigInteger(), nullable=False),
        *(sa.Column(k, sa.Numeric(6, 2), nullable=True) for k in ("tc", "dd", "gk", "ck")),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['classroom_id'], ['classrooms.id'], name=op.f('fk_student_grades_classroom_id_classrooms'), ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['student_id'], ['students.user_id'], name=op.f('fk_student_grades_student_id_students')),
        sa.PrimaryKeyConstraint('classroom_id', 'student_id', name=op.f('pk_student_grades')),
    )


def downgrade() -> None:
    op.drop_table('student_grades')
    op.drop_table('grade_schemes')
