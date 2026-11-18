"""cảnh báo sao chép mã nguồn (tuan 9)

Revision ID: 0003
Revises: 0002
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = '0003'
down_revision: Union[str, Sequence[str], None] = '0002'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table('similarity_alerts',
    sa.Column('id', sa.BigInteger(), sa.Identity(always=True), nullable=False),
    sa.Column('assignment_id', sa.BigInteger(), nullable=False),
    sa.Column('student_a', sa.BigInteger(), nullable=False),
    sa.Column('student_b', sa.BigInteger(), nullable=False),
    sa.Column('sub_a_id', sa.BigInteger(), nullable=False),
    sa.Column('sub_b_id', sa.BigInteger(), nullable=False),
    sa.Column('similarity', sa.Numeric(precision=4, scale=3), nullable=False),
    sa.Column('status', sa.String(length=10), server_default='PENDING', nullable=False),
    sa.Column('note', sa.Text(), nullable=True),
    sa.Column('reviewed_by', sa.BigInteger(), nullable=True),
    sa.Column('reviewed_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint('student_a < student_b', name=op.f('ck_similarity_alerts_pair_order')),
    sa.CheckConstraint('similarity BETWEEN 0 AND 1', name=op.f('ck_similarity_alerts_similarity')),
    sa.CheckConstraint("status IN ('PENDING', 'CONFIRMED', 'DISMISSED')", name=op.f('ck_similarity_alerts_status')),
    sa.ForeignKeyConstraint(['assignment_id'], ['assignments.id'], name=op.f('fk_similarity_alerts_assignment_id_assignments'), ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['student_a'], ['students.user_id'], name=op.f('fk_similarity_alerts_student_a_students')),
    sa.ForeignKeyConstraint(['student_b'], ['students.user_id'], name=op.f('fk_similarity_alerts_student_b_students')),
    sa.ForeignKeyConstraint(['sub_a_id'], ['submissions.id'], name=op.f('fk_similarity_alerts_sub_a_id_submissions'), ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['sub_b_id'], ['submissions.id'], name=op.f('fk_similarity_alerts_sub_b_id_submissions'), ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['reviewed_by'], ['lecturers.user_id'], name=op.f('fk_similarity_alerts_reviewed_by_lecturers')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_similarity_alerts')),
    sa.UniqueConstraint('assignment_id', 'student_a', 'student_b', name=op.f('uq_similarity_alerts_assignment_id_student_a_student_b')),
    )


def downgrade() -> None:
    op.drop_table('similarity_alerts')
