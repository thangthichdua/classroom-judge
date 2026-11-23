"""trắc nghiệm và khối tính @...@ kế thừa đồ án 1

Revision ID: 0005
Revises: 0004
Bài đại số có thêm loại câu hỏi (NUMERIC, SINGLE, MULTIPLE, LOGIC), phương án, chỉ số đáp án đúng,
quy tắc chọn đáp án và số cột trình bày. Đề của sinh viên lưu luôn đề đã tính và phương án đã xáo,
vì khối @...@ (tích phân, giới hạn) tốn thời gian tính lại mỗi lần mở đề.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = '0005'
down_revision: Union[str, Sequence[str], None] = '0004'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

JSON_LIST = dict(server_default=sa.text("'[]'::jsonb"), nullable=False)


def upgrade() -> None:
    op.add_column('algebra_assignments', sa.Column('question_type', sa.String(length=10), server_default='NUMERIC', nullable=False))
    op.add_column('algebra_assignments', sa.Column('options', postgresql.JSONB(astext_type=sa.Text()), **JSON_LIST))
    op.add_column('algebra_assignments', sa.Column('correct', postgresql.JSONB(astext_type=sa.Text()), **JSON_LIST))
    op.add_column('algebra_assignments', sa.Column('logic_rule', sa.Text(), server_default='', nullable=False))
    op.add_column('algebra_assignments', sa.Column('columns', sa.SmallInteger(), server_default='1', nullable=False))
    op.create_check_constraint(
        op.f('ck_algebra_assignments_question_type'), 'algebra_assignments',
        "question_type IN ('NUMERIC', 'SINGLE', 'MULTIPLE', 'LOGIC')",
    )
    op.create_check_constraint(op.f('ck_algebra_assignments_columns'), 'algebra_assignments', 'columns IN (1, 2, 4)')
    op.add_column('algebra_instances', sa.Column('statement', sa.Text(), nullable=True))
    op.add_column('algebra_instances', sa.Column('choices', postgresql.JSONB(astext_type=sa.Text()), nullable=True))


def downgrade() -> None:
    op.drop_column('algebra_instances', 'choices')
    op.drop_column('algebra_instances', 'statement')
    op.drop_constraint(op.f('ck_algebra_assignments_columns'), 'algebra_assignments', type_='check')
    op.drop_constraint(op.f('ck_algebra_assignments_question_type'), 'algebra_assignments', type_='check')
    for col in ('columns', 'logic_rule', 'correct', 'options', 'question_type'):
        op.drop_column('algebra_assignments', col)
