"""bảng tin lớp học: trả lời bài đăng, tiêu đề không bắt buộc

Revision ID: 0008
Revises: 0007
Dùng lại bảng announcements: thêm parent_id (trả lời một bài đăng), tiêu đề chỉ có ở bài đăng dạng thông báo.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = '0008'
down_revision: Union[str, Sequence[str], None] = '0007'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('announcements', sa.Column('parent_id', sa.BigInteger(), nullable=True))
    op.create_foreign_key(
        op.f('fk_announcements_parent_id_announcements'), 'announcements', 'announcements',
        ['parent_id'], ['id'], ondelete='CASCADE',
    )
    op.create_index(op.f('ix_announcements_parent_id'), 'announcements', ['parent_id'], unique=False)
    op.alter_column('announcements', 'title', nullable=True)


def downgrade() -> None:
    op.execute("DELETE FROM announcements WHERE parent_id IS NOT NULL")
    op.execute("UPDATE announcements SET title = '' WHERE title IS NULL")
    op.alter_column('announcements', 'title', nullable=False)
    op.drop_index(op.f('ix_announcements_parent_id'), table_name='announcements')
    op.drop_constraint(op.f('fk_announcements_parent_id_announcements'), 'announcements', type_='foreignkey')
    op.drop_column('announcements', 'parent_id')
