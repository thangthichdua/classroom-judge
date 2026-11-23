"""mã lớp học do phòng đào tạo cấp

Revision ID: 0004
Revises: 0003
Mỗi học phần có nhiều lớp, mỗi lớp một mã 6 chữ số (khác mã tham gia), không trùng trong một học kỳ.
Lớp tạo trước bản này (chỉ có ở CSDL phát triển) được gán mã tạm từ id để đặt được NOT NULL.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = '0004'
down_revision: Union[str, Sequence[str], None] = '0003'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('classrooms', sa.Column('class_code', sa.String(length=6), nullable=True))
    op.execute("UPDATE classrooms SET class_code = lpad(id::text, 6, '0')")
    op.alter_column('classrooms', 'class_code', nullable=False)
    op.create_check_constraint(op.f('ck_classrooms_class_code'), 'classrooms', "class_code ~ '^[0-9]{6}$'")
    op.create_unique_constraint(
        op.f('uq_classrooms_semester_class_code'), 'classrooms', ['semester', 'class_code']
    )


def downgrade() -> None:
    op.drop_constraint(op.f('uq_classrooms_semester_class_code'), 'classrooms', type_='unique')
    op.drop_constraint(op.f('ck_classrooms_class_code'), 'classrooms', type_='check')
    op.drop_column('classrooms', 'class_code')
