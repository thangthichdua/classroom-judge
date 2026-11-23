"""lịch học theo giờ hoặc theo tiết, buổi học bù

Revision ID: 0007
Revises: 0006
Lịch cố định có thêm giờ bắt đầu/kết thúc (tiết không bắt buộc nữa); bảng class_makeups cho buổi học bù.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = '0007'
down_revision: Union[str, Sequence[str], None] = '0006'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

PERIOD_CHECK = "(period_from IS NULL) = (period_to IS NULL) AND (period_from IS NULL OR period_from <= period_to)"
# Giờ tiết 1-12 (giống app.schemas.PERIODS) để điền giờ cho lịch đã có
PERIOD_TIMES = (
    "(1,'06:45','07:30'),(2,'07:30','08:15'),(3,'08:25','09:10'),(4,'09:20','10:05'),(5,'10:15','11:00'),"
    "(6,'11:00','11:45'),(7,'12:30','13:15'),(8,'13:15','14:00'),(9,'14:10','14:55'),(10,'15:05','15:50'),"
    "(11,'16:00','16:45'),(12,'16:45','17:30')"
)


def upgrade() -> None:
    op.add_column('class_schedules', sa.Column('start_time', sa.Time(), nullable=True))
    op.add_column('class_schedules', sa.Column('end_time', sa.Time(), nullable=True))
    op.execute(f"""
        UPDATE class_schedules s SET start_time = a.s::time, end_time = b.e::time
        FROM (VALUES {PERIOD_TIMES}) a(p, s, x), (VALUES {PERIOD_TIMES}) b(p, y, e)
        WHERE a.p = s.period_from AND b.p = s.period_to
    """)
    # Tiết ngoài 1-12 (dữ liệu cũ cho phép tới 15) coi là buổi tối
    op.execute("UPDATE class_schedules SET start_time = '17:45', end_time = '20:00' WHERE start_time IS NULL")
    op.alter_column('class_schedules', 'start_time', nullable=False)
    op.alter_column('class_schedules', 'end_time', nullable=False)
    op.alter_column('class_schedules', 'period_from', nullable=True)
    op.alter_column('class_schedules', 'period_to', nullable=True)
    op.drop_constraint(op.f('ck_class_schedules_period'), 'class_schedules', type_='check')
    op.create_check_constraint(op.f('ck_class_schedules_period'), 'class_schedules', PERIOD_CHECK)
    op.create_check_constraint(op.f('ck_class_schedules_time'), 'class_schedules', 'start_time < end_time')

    op.create_table(
        'class_makeups',
        sa.Column('id', sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column('classroom_id', sa.BigInteger(), nullable=False),
        sa.Column('session_date', sa.Date(), nullable=False),
        sa.Column('period_from', sa.SmallInteger(), nullable=True),
        sa.Column('period_to', sa.SmallInteger(), nullable=True),
        sa.Column('start_time', sa.Time(), nullable=False),
        sa.Column('end_time', sa.Time(), nullable=False),
        sa.Column('room', sa.String(length=20), nullable=False),
        sa.Column('replaces_date', sa.Date(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.CheckConstraint(PERIOD_CHECK, name=op.f('ck_class_makeups_period')),
        sa.CheckConstraint('start_time < end_time', name=op.f('ck_class_makeups_time')),
        sa.ForeignKeyConstraint(['classroom_id'], ['classrooms.id'], name=op.f('fk_class_makeups_classroom_id_classrooms'), ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_class_makeups')),
    )
    op.create_index(op.f('ix_class_makeups_classroom_id'), 'class_makeups', ['classroom_id'], unique=False)


def downgrade() -> None:
    op.drop_index(op.f('ix_class_makeups_classroom_id'), table_name='class_makeups')
    op.drop_table('class_makeups')
    op.execute("DELETE FROM class_schedules WHERE period_from IS NULL")  # lịch theo giờ không biểu diễn được bằng tiết
    op.drop_constraint(op.f('ck_class_schedules_time'), 'class_schedules', type_='check')
    op.drop_constraint(op.f('ck_class_schedules_period'), 'class_schedules', type_='check')
    op.create_check_constraint(op.f('ck_class_schedules_period'), 'class_schedules', 'period_from <= period_to')
    op.alter_column('class_schedules', 'period_from', nullable=False)
    op.alter_column('class_schedules', 'period_to', nullable=False)
    op.drop_column('class_schedules', 'end_time')
    op.drop_column('class_schedules', 'start_time')
