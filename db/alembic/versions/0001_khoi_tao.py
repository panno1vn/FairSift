"""Mốc khởi tạo — lược đồ dựng bằng db/install.sh

Revision ID: 0001
Revises:
Ngày tạo: 2026-09-16

Đây là revision RỖNG, cố ý.

Lược đồ đầy đủ không chỉ có bảng: còn role ở mức cụm, GRANT theo cột, 68 chính
sách Row Level Security, 25 trigger, 7 view và bảng chia phân mảnh. Autogenerate
của Alembic không nhìn thấy những thứ đó, nên nếu để revision này dựng bảng thì
sẽ có hai đường dựng lược đồ song song và chúng sẽ lệch nhau.

Cách làm ở đây:
  * Dựng lần đầu   ->  ./db/install.sh  (chạy db/sql/, sinh từ models + ddl),
                       rồi `alembic stamp head` để đánh dấu đã ở mốc này.
  * Đổi lược đồ về sau -> sửa db/models/*.py, chạy
                       `alembic revision --autogenerate -m "..."` cho các
                       database đang chạy, và `python3 tools/build_sql.py`
                       cho các lần cài mới.
"""
from __future__ import annotations

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
