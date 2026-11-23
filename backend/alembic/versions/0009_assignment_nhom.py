"""assignment kiểu Teams: nhóm nhiều bài tập chung hạn nộp

Revision ID: 0009
Revises: 0008
Mỗi bài tập thuộc một assignment_groups. Bài đã có được bọc trong một nhóm riêng (cùng tên, cùng hạn).
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = '0009'
down_revision: Union[str, Sequence[str], None] = '0008'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'assignment_groups',
        sa.Column('id', sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column('classroom_id', sa.BigInteger(), nullable=False),
        sa.Column('title', sa.String(length=200), nullable=False),
        sa.Column('description', sa.Text(), server_default='', nullable=False),
        sa.Column('due_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('close_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('legacy_assignment_id', sa.BigInteger(), nullable=True),  # chỉ dùng trong lúc chuyển dữ liệu
        sa.CheckConstraint('due_at <= close_at', name=op.f('ck_assignment_groups_due_before_close')),
        sa.ForeignKeyConstraint(['classroom_id'], ['classrooms.id'], name=op.f('fk_assignment_groups_classroom_id_classrooms'), ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_assignment_groups')),
    )
    op.create_index(op.f('ix_assignment_groups_classroom_id'), 'assignment_groups', ['classroom_id'], unique=False)
    op.execute("""
        INSERT INTO assignment_groups (classroom_id, title, due_at, close_at, created_at, legacy_assignment_id)
        SELECT classroom_id, title, due_at, close_at, created_at, id FROM assignments
    """)
    op.add_column('assignments', sa.Column('group_id', sa.BigInteger(), nullable=True))
    op.execute("UPDATE assignments a SET group_id = g.id FROM assignment_groups g WHERE g.legacy_assignment_id = a.id")
    op.alter_column('assignments', 'group_id', nullable=False)
    op.drop_column('assignment_groups', 'legacy_assignment_id')
    op.create_foreign_key(
        op.f('fk_assignments_group_id_assignment_groups'), 'assignments', 'assignment_groups',
        ['group_id'], ['id'], ondelete='CASCADE',
    )
    op.create_index(op.f('ix_assignments_group_id'), 'assignments', ['group_id'], unique=False)


def downgrade() -> None:
    op.drop_index(op.f('ix_assignments_group_id'), table_name='assignments')
    op.drop_constraint(op.f('fk_assignments_group_id_assignment_groups'), 'assignments', type_='foreignkey')
    op.drop_column('assignments', 'group_id')
    op.drop_index(op.f('ix_assignment_groups_classroom_id'), table_name='assignment_groups')
    op.drop_table('assignment_groups')
