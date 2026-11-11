"""judge engine (tuan 8): thông báo lỗi biên dịch, vai trò judge_worker quyền tối thiểu

Revision ID: 0002
Revises: 0001
Vai trò judge_worker theo thiết kế tuần 6, Mục 3.4. Tạo ở dạng NOLOGIN; mật khẩu đặt riêng
(scripts.dev_secrets) để không nằm trong mã. Vai trò là đối tượng của cả cụm PostgreSQL nên chỉ tạo
khi chưa có, và downgrade chỉ thu hồi quyền trên CSDL này chứ không xóa vai trò.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = '0002'
down_revision: Union[str, Sequence[str], None] = '0001'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('submissions', sa.Column('judge_message', sa.Text(), nullable=True))
    op.create_check_constraint(
        op.f('ck_submissions_judge_message_size'), 'submissions', 'octet_length(judge_message) <= 4096'
    )
    op.execute("""
        DO $$ BEGIN
            IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'judge_worker') THEN
                CREATE ROLE judge_worker NOLOGIN;
            END IF;
        END $$
    """)
    op.execute("GRANT USAGE ON SCHEMA public TO judge_worker")
    op.execute(
        "GRANT SELECT ON submissions, assignments, coding_assignments, test_cases, files, student_assignments"
        " TO judge_worker"
    )
    op.execute("GRANT UPDATE (judge_status, verdict, auto_score, judge_message) ON submissions TO judge_worker")
    op.execute("GRANT UPDATE (official_sub_id) ON student_assignments TO judge_worker")
    op.execute("GRANT INSERT ON test_results TO judge_worker")


def downgrade() -> None:
    op.execute("REVOKE ALL ON ALL TABLES IN SCHEMA public FROM judge_worker")
    op.execute("REVOKE USAGE ON SCHEMA public FROM judge_worker")
    op.drop_constraint(op.f('ck_submissions_judge_message_size'), 'submissions', type_='check')
    op.drop_column('submissions', 'judge_message')
