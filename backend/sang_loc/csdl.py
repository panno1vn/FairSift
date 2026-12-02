"""Lớp truy cập cơ sở dữ liệu — chỗ DUY NHẤT trong backend được mở kết nối.

Mô hình phân quyền ở ``db/README.md``: pool đăng nhập bằng ``dis_app`` (NOINHERIT, tự nó
không có quyền bảng nào), mỗi giao dịch chuyển sang đúng một role nghiệp vụ:

    SET LOCAL ROLE dis_tuyen_dung;
    SELECT set_config('app.nguoi_dung_id', '<uuid>', true);

Cả hai chỉ có hiệu lực trong giao dịch. Hết giao dịch (commit hay rollback), kết nối trả về
pool ở trạng thái ``dis_app`` trắng quyền, nên hai request dùng chung một kết nối không lẫn
quyền của nhau (``tests/test_csdl.py``). Code nào lỡ ``commit()`` giữa chừng thì phần còn lại
chạy bằng ``dis_app`` và bị từ chối — hỏng theo hướng an toàn.

Không dùng ORM ở đây: nhiều bảng chỉ cấp quyền theo cột (``12_phan_quyen.sql``), mà
``INSERT ... RETURNING`` của ORM đọc lại mọi cột nên sẽ vấp quyền. Câu SQL viết tường minh.
"""
from __future__ import annotations

import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from functools import lru_cache

import sqlalchemy as sa
from sqlalchemy.engine import Connection, Engine

from .cau_hinh import cau_hinh

#: Role nghiệp vụ backend được phép SET ROLE sang. Tên role không truyền được qua tham số
#: SQL, nên chỉ nhận đúng các giá trị trong tập này.
ROLE_NGUOI_DUNG = ("dis_ung_vien", "dis_tuyen_dung", "dis_truong_bo_phan", "dis_quan_tri")
ROLE_DICH_VU_AI = "dis_dich_vu_ai"
#: Người chưa đăng nhập (trang tuyển dụng công khai): chỉ đọc hai view công khai, không gắn người dùng nào.
ROLE_KHACH = "dis_khach"
#: Tiến trình gửi thư: chỉ đọc / cập nhật hàng đợi core.thu_cho_gui.
ROLE_GUI_THU = "dis_gui_thu"
ROLE_HOP_LE = frozenset((*ROLE_NGUOI_DUNG, ROLE_DICH_VU_AI, ROLE_KHACH, ROLE_GUI_THU))


def _doc_numeric_thanh_float(ket_noi_dbapi, _ban_ghi) -> None:
    """``numeric`` (điểm, trọng số, độ tin cậy…) đọc thành ``float`` thay vì ``Decimal``: JSON của API
    trả số chứ không trả chuỗi ("100.00" < "99" khi so như chuỗi). Điểm lưu 2 chữ số thập phân, trọng số
    4 chữ số — float đủ chính xác."""
    from psycopg.types.numeric import FloatLoader
    ket_noi_dbapi.adapters.register_loader("numeric", FloatLoader)


@lru_cache
def dong_co() -> Engine:
    ch = cau_hinh()
    e = _tao_dong_co(ch)
    sa.event.listen(e, "connect", _doc_numeric_thanh_float)
    return e


def _tao_dong_co(ch) -> Engine:
    return sa.create_engine(
        ch.csdl_url.get_secret_value(),
        pool_size=ch.csdl_pool,
        max_overflow=ch.csdl_pool_them,
        pool_pre_ping=True,
        pool_use_lifo=True,      # kết nối vừa trả dùng lại trước; kết nối thừa nằm yên rồi được đóng
        pool_recycle=1800,
        connect_args={"application_name": "sang_loc"},
    )


@contextmanager
def giao_dich(role: str, nguoi_dung_id: uuid.UUID | None = None,
              dia_chi_ip: str | None = None) -> Iterator[Connection]:
    """Một giao dịch chạy bằng ``role``. Commit khi khối lệnh kết thúc bình thường."""
    if role not in ROLE_HOP_LE:
        raise ValueError(f"role không hợp lệ: {role!r}")
    with dong_co().begin() as ket_noi:
        ket_noi.exec_driver_sql(f'SET LOCAL ROLE "{role}"')
        ket_noi.execute(
            sa.text("SELECT set_config('app.nguoi_dung_id', :id, true),"
                    "       set_config('app.dia_chi_ip', :ip, true)"),
            {"id": str(nguoi_dung_id) if nguoi_dung_id else "", "ip": dia_chi_ip or ""},
        )
        yield ket_noi


@contextmanager
def giao_dich_xac_thuc() -> Iterator[Connection]:
    """Giao dịch bằng chính ``dis_app``, KHÔNG SET ROLE: chỉ gọi được các hàm xác thực
    (``db/ddl/04_ham_view_core.sql``; phép thử phân quyền 17, 27)."""
    with dong_co().begin() as ket_noi:
        yield ket_noi


def kiem_rang_buoc_ngay(ket_noi: Connection) -> None:
    """Chạy ngay các ràng buộc DEFERRABLE (tổng trọng số tiêu chí = 100%).

    Không gọi thì lỗi chỉ nổ lúc COMMIT, sau khi endpoint đã trả về — người dùng nhận lỗi 500
    thay vì thông báo rõ ràng.
    """
    ket_noi.exec_driver_sql("SET CONSTRAINTS ALL IMMEDIATE")
