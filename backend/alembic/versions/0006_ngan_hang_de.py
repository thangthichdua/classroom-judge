"""ngân hàng đề của giảng viên

Revision ID: 0006
Revises: 0005
Mỗi giảng viên có ngân hàng câu hỏi riêng, phân theo học phần, chủ đề (giảng viên tự thêm bớt) và độ khó 1-5 sao.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = '0006'
down_revision: Union[str, Sequence[str], None] = '0005'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'bank_topics',
        sa.Column('id', sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column('lecturer_id', sa.BigInteger(), nullable=False),
        sa.Column('course_code', sa.String(length=10), nullable=False),
        sa.Column('name', sa.String(length=100), nullable=False),
        sa.ForeignKeyConstraint(['lecturer_id'], ['lecturers.user_id'], name=op.f('fk_bank_topics_lecturer_id_lecturers'), ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['course_code'], ['courses.code'], name=op.f('fk_bank_topics_course_code_courses')),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_bank_topics')),
        sa.UniqueConstraint('lecturer_id', 'course_code', 'name', name=op.f('uq_bank_topics_lecturer_id_course_code_name')),
    )
    op.create_table(
        'bank_questions',
        sa.Column('id', sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column('lecturer_id', sa.BigInteger(), nullable=False),
        sa.Column('course_code', sa.String(length=10), nullable=False),
        sa.Column('topic_id', sa.BigInteger(), nullable=True),
        sa.Column('difficulty', sa.SmallInteger(), nullable=False),
        sa.Column('type', sa.String(length=10), nullable=False),
        sa.Column('title', sa.String(length=200), nullable=False),
        sa.Column('description', sa.Text(), server_default='', nullable=False),
        sa.Column('spec', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.CheckConstraint('difficulty BETWEEN 1 AND 5', name=op.f('ck_bank_questions_difficulty')),
        sa.CheckConstraint("type IN ('CODING', 'ALGEBRA')", name=op.f('ck_bank_questions_type')),
        sa.ForeignKeyConstraint(['lecturer_id'], ['lecturers.user_id'], name=op.f('fk_bank_questions_lecturer_id_lecturers'), ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['course_code'], ['courses.code'], name=op.f('fk_bank_questions_course_code_courses')),
        sa.ForeignKeyConstraint(['topic_id'], ['bank_topics.id'], name=op.f('fk_bank_questions_topic_id_bank_topics'), ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_bank_questions')),
    )
    op.create_index('ix_bank_questions_lecturer_id_course_code', 'bank_questions', ['lecturer_id', 'course_code'])


def downgrade() -> None:
    op.drop_index('ix_bank_questions_lecturer_id_course_code', table_name='bank_questions')
    op.drop_table('bank_questions')
    op.drop_table('bank_topics')
