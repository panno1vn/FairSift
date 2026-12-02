"""Schema ``ho_so`` — tệp CV gốc và dữ liệu do AI trích xuất.

Khác ERD ban đầu: quan hệ HoSoCV – ThongTinTrichXuat đổi từ 1–1 thành 1–N.
Báo cáo nói "kết quả trích xuất có thể được sinh lại khi mô hình nâng cấp", mà
1–1 thì lần trích xuất mới đè mất lần cũ. Giữ 1–N và đánh dấu bản mới nhất bằng
``la_ban_moi_nhat`` (chỉ mục duy nhất từng phần), nhờ vậy vẫn so sánh được kết
quả giữa hai phiên bản mô hình.
"""
from __future__ import annotations

import datetime as dt
import decimal
import uuid

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import (
    D_DIEN_THOAI,
    D_EMAIL,
    D_TY_LE,
    Base,
    khoa_chinh,
    ngay_cap_nhat,
    ngay_tao,
)
from .kieu import (
    E_DINH_DANG_CV,
    E_MUC_DO_KY_NANG,
    E_NGUON_TRICH_XUAT,
    E_TRANG_THAI_BOC_TACH,
    DinhDangCV,
    MucDoKyNang,
    NguonTrichXuat,
    TrangThaiBocTach,
)

#: Giới hạn dung lượng tệp CV, khớp với yêu cầu "≤ 5 MB" ở mục 5.1 của báo cáo.
#: Viết cả hai dạng: hằng số cho mã Python, biểu thức nguyên văn cho câu CHECK
#: để người đọc lược đồ thấy ngay "5 MB" chứ không phải một số 7 chữ số.
KICH_THUOC_TOI_DA = 5 * 1024 * 1024
_KICH_THUOC_SQL = "5 * 1024 * 1024"


class HoSoCV(Base):
    __tablename__ = "ho_so_cv"
    __table_args__ = (
        sa.CheckConstraint(
            f"kich_thuoc_byte > 0 AND kich_thuoc_byte <= {_KICH_THUOC_SQL}"
        ),
        sa.CheckConstraint("octet_length(ma_bam_tep) = 32"),
        sa.CheckConstraint("phien_ban > 0"),
        sa.CheckConstraint("so_lan_thu BETWEEN 0 AND 3"),
        sa.CheckConstraint(
            "trang_thai_boc_tach <> 'that_bai' OR loi_gan_nhat IS NOT NULL",
            name="cv_that_bai_co_loi_ck",
        ),
        # Cùng một ứng viên nộp lại đúng tệp cũ thì không tạo bản ghi mới.
        sa.Index("ho_so_cv_ma_bam_uq", "ung_vien_id", "ma_bam_tep", unique=True,
                 postgresql_where=sa.text("ngay_xoa IS NULL")),
        sa.Index("ho_so_cv_phien_ban_uq", "ung_vien_id", "phien_ban", unique=True,
                 postgresql_where=sa.text("ngay_xoa IS NULL")),
        # Hàng đợi của dịch vụ AI lấy việc theo chỉ mục này.
        sa.Index("ho_so_cv_hang_doi_idx", "trang_thai_boc_tach", "ngay_tai_len",
                 postgresql_where=sa.text(
                     "trang_thai_boc_tach IN ('cho_xu_ly', 'cho_xu_ly_lai')"
                 )),
        sa.Index("ho_so_cv_ung_vien_idx", "ung_vien_id", sa.text("phien_ban DESC"),
                 postgresql_where=sa.text("ngay_xoa IS NULL")),
        {"schema": "ho_so"},
    )

    cv_id: Mapped[uuid.UUID] = khoa_chinh()
    ung_vien_id: Mapped[uuid.UUID] = mapped_column(
        sa.ForeignKey("core.ung_vien.ung_vien_id", ondelete="CASCADE"), nullable=False
    )
    ten_tep: Mapped[str] = mapped_column(sa.Text, nullable=False)
    khoa_luu_tru: Mapped[str] = mapped_column(
        sa.Text, nullable=False, unique=True,
        comment="Khoá tệp trong kho lưu trữ; tệp chỉ tải được qua API có xác thực, kiểm RLS và ghi nhật ký "
                "truy cập, không public",
    )
    dinh_dang: Mapped[DinhDangCV] = mapped_column(E_DINH_DANG_CV, nullable=False)
    kich_thuoc_byte: Mapped[int] = mapped_column(sa.Integer, nullable=False)
    # SHA-256 của tệp: nộp lại đúng tệp cũ thì dùng lại kết quả trích xuất, đỡ
    # một lần gọi mô hình ngôn ngữ (xem mục rủi ro chi phí trong báo cáo).
    ma_bam_tep: Mapped[bytes] = mapped_column(postgresql.BYTEA, nullable=False)
    phien_ban: Mapped[int] = mapped_column(
        sa.SmallInteger, nullable=False, server_default=sa.text("1")
    )
    trang_thai_boc_tach: Mapped[TrangThaiBocTach] = mapped_column(
        E_TRANG_THAI_BOC_TACH, nullable=False, server_default=sa.text("'cho_xu_ly'")
    )
    so_lan_thu: Mapped[int] = mapped_column(
        sa.SmallInteger, nullable=False, server_default=sa.text("0")
    )
    loi_gan_nhat: Mapped[str | None] = mapped_column(sa.Text)
    ngay_tai_len: Mapped[dt.datetime] = ngay_tao()
    ngay_cap_nhat: Mapped[dt.datetime] = ngay_cap_nhat()
    ngay_xoa: Mapped[dt.datetime | None] = mapped_column(sa.DateTime(timezone=True))
    ngay_xoa_tep: Mapped[dt.datetime | None] = mapped_column(
        sa.DateTime(timezone=True),
        comment="Lúc xoá tệp gốc khỏi kho lưu trữ (hồ sơ hết hạn lưu, Luật Bảo vệ dữ liệu cá nhân 2025) — dòng giữ lại "
                "cho thống kê",
    )

    ung_vien: Mapped["UngVien"] = relationship(back_populates="ho_so_cv")  # noqa: F821
    trich_xuat: Mapped[list[ThongTinTrichXuat]] = relationship(
        back_populates="ho_so_cv", cascade="all, delete-orphan"
    )


class ThongTinTrichXuat(Base):
    __tablename__ = "thong_tin_trich_xuat"
    __table_args__ = (
        sa.CheckConstraint("do_tin_cay BETWEEN 0 AND 1"),
        sa.CheckConstraint(
            "can_kiem_tra_tay = false OR ly_do_kiem_tra_tay IS NOT NULL",
            name="trich_xuat_kiem_tra_tay_ck",
        ),
        # Mỗi CV chỉ có đúng một bản trích xuất "mới nhất".
        sa.Index("trich_xuat_moi_nhat_uq", "cv_id", unique=True,
                 postgresql_where=sa.text("la_ban_moi_nhat")),
        sa.Index("trich_xuat_cv_idx", "cv_id", sa.text("ngay_trich_xuat DESC")),
        sa.Index("trich_xuat_kiem_tra_tay_idx", sa.text("ngay_trich_xuat DESC"),
                 postgresql_where=sa.text("can_kiem_tra_tay")),
        sa.Index("trich_xuat_du_lieu_tho_idx", "du_lieu_tho",
                 postgresql_using="gin",
                 postgresql_ops={"du_lieu_tho": "jsonb_path_ops"}),
        # Bản do người sửa / bổ sung phải có người đứng tên (0014, giai đoạn 5 của kế hoạch đợt 2).
        sa.CheckConstraint(
            "nguon_trich_xuat = 'ai_trich_xuat' OR nguoi_sua_id IS NOT NULL",
            name="trich_xuat_ban_sua_ck",
        ),
        # Cặp "AI đọc / người sửa": tìm bản sửa của một bản AI.
        sa.Index("trich_xuat_sua_tu_idx", "sua_tu_id",
                 postgresql_where=sa.text("sua_tu_id IS NOT NULL")),
        {"schema": "ho_so"},
    )

    trich_xuat_id: Mapped[uuid.UUID] = khoa_chinh()
    cv_id: Mapped[uuid.UUID] = mapped_column(
        sa.ForeignKey("ho_so.ho_so_cv.cv_id", ondelete="CASCADE"), nullable=False
    )
    phien_ban_mo_hinh_id: Mapped[uuid.UUID] = mapped_column(
        sa.ForeignKey("danh_muc.phien_ban_mo_hinh.phien_ban_id"), nullable=False
    )
    ho_ten_tren_cv: Mapped[str | None] = mapped_column(sa.Text)
    email_lien_he: Mapped[str | None] = mapped_column(D_EMAIL)
    dien_thoai: Mapped[str | None] = mapped_column(D_DIEN_THOAI)
    tom_tat: Mapped[str | None] = mapped_column(sa.Text)
    do_tin_cay: Mapped[decimal.Decimal] = mapped_column(
        sa.Numeric(4, 3), nullable=False,
        comment="Độ tin cậy do mô hình tự đánh giá, thang 0 – 1",
    )
    can_kiem_tra_tay: Mapped[bool] = mapped_column(
        sa.Boolean, nullable=False, server_default=sa.false()
    )
    ly_do_kiem_tra_tay: Mapped[str | None] = mapped_column(sa.Text)
    du_lieu_tho: Mapped[dict] = mapped_column(
        postgresql.JSONB, nullable=False, server_default=sa.text("'{}'::jsonb"),
        comment="Bản JSON thô mô hình trả về, giữ lại để đối chiếu khi có khiếu nại; bản người sửa thì là "
                "bản của AI với số năm / bậc học người khai đè lên, kèm khoá nguoi_sua",
    )
    la_ban_moi_nhat: Mapped[bool] = mapped_column(
        sa.Boolean, nullable=False, server_default=sa.true()
    )
    ngay_trich_xuat: Mapped[dt.datetime] = ngay_tao()
    # Ghi lại việc ứng viên / chuyên viên sửa kết quả AI (UC-04). Sửa không ghi đè bản của AI: hàm
    # ho_so.sua_trich_xuat tạo một bản MỚI (nguon_trich_xuat, sua_tu_id) — bản cũ giữ lại làm nhãn người.
    nguoi_sua_id: Mapped[uuid.UUID | None] = mapped_column(
        sa.ForeignKey("core.nguoi_dung.nguoi_dung_id")
    )
    ngay_sua: Mapped[dt.datetime | None] = mapped_column(sa.DateTime(timezone=True))
    nguon_trich_xuat: Mapped[NguonTrichXuat] = mapped_column(
        E_NGUON_TRICH_XUAT, nullable=False, server_default=sa.text("'ai_trich_xuat'"),
        comment="Ai làm ra bản này: bộ trích, ứng viên tự sửa, hay chuyên viên bổ sung",
    )
    sua_tu_id: Mapped[uuid.UUID | None] = mapped_column(
        sa.ForeignKey("ho_so.thong_tin_trich_xuat.trich_xuat_id", ondelete="SET NULL"),
        comment="Bản được sửa (bản AI đọc); NULL nếu là bản AI hoặc người nhập khi AI không đọc được CV",
    )

    ho_so_cv: Mapped[HoSoCV] = relationship(back_populates="trich_xuat")
    hoc_van: Mapped[list[HocVan]] = relationship(
        back_populates="trich_xuat", cascade="all, delete-orphan"
    )
    kinh_nghiem: Mapped[list[KinhNghiem]] = relationship(
        back_populates="trich_xuat", cascade="all, delete-orphan"
    )
    ky_nang: Mapped[list[CvKyNang]] = relationship(
        back_populates="trich_xuat", cascade="all, delete-orphan"
    )
    ngoai_ngu: Mapped[list[NgoaiNguCV]] = relationship(
        back_populates="trich_xuat", cascade="all, delete-orphan"
    )


class HocVan(Base):
    __tablename__ = "hoc_van"
    __table_args__ = (
        sa.CheckConstraint(
            "nam_tot_nghiep BETWEEN 1950 "
            "AND EXTRACT(YEAR FROM CURRENT_DATE)::int + 6"
        ),
        sa.CheckConstraint("diem_trung_binh BETWEEN 0 AND 10"),
        sa.CheckConstraint("thang_diem IN (4, 10, 100)"),
        sa.Index("hoc_van_trich_xuat_idx", "trich_xuat_id"),
        {"schema": "ho_so"},
    )

    hoc_van_id: Mapped[uuid.UUID] = khoa_chinh()
    trich_xuat_id: Mapped[uuid.UUID] = mapped_column(
        sa.ForeignKey("ho_so.thong_tin_trich_xuat.trich_xuat_id", ondelete="CASCADE"),
        nullable=False,
    )
    truong: Mapped[str] = mapped_column(sa.Text, nullable=False)
    bac_id: Mapped[uuid.UUID | None] = mapped_column(
        sa.ForeignKey("danh_muc.bac_hoc_van.bac_id")
    )
    bang_cap: Mapped[str | None] = mapped_column(sa.Text)
    chuyen_nganh: Mapped[str | None] = mapped_column(sa.Text)
    nam_tot_nghiep: Mapped[int | None] = mapped_column(sa.SmallInteger)
    diem_trung_binh: Mapped[decimal.Decimal | None] = mapped_column(sa.Numeric(4, 2))
    thang_diem: Mapped[int | None] = mapped_column(
        sa.SmallInteger, server_default=sa.text("10")
    )
    thu_tu: Mapped[int] = mapped_column(
        sa.SmallInteger, nullable=False, server_default=sa.text("1")
    )

    trich_xuat: Mapped[ThongTinTrichXuat] = relationship(back_populates="hoc_van")


#: Số tháng của một giai đoạn đã kết thúc. Giai đoạn đang làm (den_thang IS NULL)
#: để NULL, vì biểu thức cột sinh không được phụ thuộc vào ngày hiện tại; chỗ nào
#: cần tính cả giai đoạn đang làm thì gọi ho_so.so_thang_kinh_nghiem().
_SO_THANG = """
                      CASE WHEN den_thang IS NULL THEN NULL
                           ELSE GREATEST(0,
                                  (EXTRACT(YEAR  FROM age(den_thang::timestamp, tu_thang::timestamp)) * 12
                                 + EXTRACT(MONTH FROM age(den_thang::timestamp, tu_thang::timestamp)))::int)
                      END
                  """


class KinhNghiem(Base):
    __tablename__ = "kinh_nghiem"
    __table_args__ = (
        sa.CheckConstraint(
            "den_thang IS NULL OR den_thang >= tu_thang", name="kinh_nghiem_khoang_ck"
        ),
        sa.Index("kinh_nghiem_trich_xuat_idx", "trich_xuat_id"),
        {"schema": "ho_so"},
    )

    kinh_nghiem_id: Mapped[uuid.UUID] = khoa_chinh()
    trich_xuat_id: Mapped[uuid.UUID] = mapped_column(
        sa.ForeignKey("ho_so.thong_tin_trich_xuat.trich_xuat_id", ondelete="CASCADE"),
        nullable=False,
    )
    cong_ty: Mapped[str] = mapped_column(sa.Text, nullable=False)
    chuc_danh: Mapped[str] = mapped_column(sa.Text, nullable=False)
    tu_thang: Mapped[dt.date] = mapped_column(sa.Date, nullable=False)
    den_thang: Mapped[dt.date | None] = mapped_column(
        sa.Date, comment="NULL = đang làm"
    )
    mo_ta_cong_viec: Mapped[str | None] = mapped_column(sa.Text)
    so_thang: Mapped[int | None] = mapped_column(
        sa.Integer, sa.Computed(_SO_THANG, persisted=True)
    )
    thu_tu: Mapped[int] = mapped_column(
        sa.SmallInteger, nullable=False, server_default=sa.text("1")
    )

    trich_xuat: Mapped[ThongTinTrichXuat] = relationship(back_populates="kinh_nghiem")


class CvKyNang(Base):
    """Kỹ năng đọc được từ CV, đã hoặc chưa khớp về danh mục chuẩn."""

    __tablename__ = "cv_ky_nang"
    __table_args__ = (
        sa.CheckConstraint("so_nam_su_dung BETWEEN 0 AND 60"),
        sa.CheckConstraint(
            "(ky_nang_id IS NULL AND do_khop_danh_muc IS NULL)"
            " OR (ky_nang_id IS NOT NULL AND do_khop_danh_muc IS NOT NULL)",
            name="cv_ky_nang_khop_ck",
        ),
        # Một kỹ năng chuẩn chỉ xuất hiện một lần trong cùng bản trích xuất.
        sa.Index("cv_ky_nang_uq", "trich_xuat_id", "ky_nang_id", unique=True,
                 postgresql_where=sa.text("ky_nang_id IS NOT NULL")),
        sa.Index("cv_ky_nang_ky_nang_idx", "ky_nang_id"),
        # Kỹ năng chưa khớp danh mục -> hàng chờ để quản trị viên bổ sung từ điển.
        sa.Index("cv_ky_nang_chua_khop_idx", "ten_tho",
                 postgresql_where=sa.text("ky_nang_id IS NULL")),
        {"schema": "ho_so"},
    )

    cv_ky_nang_id: Mapped[uuid.UUID] = khoa_chinh()
    trich_xuat_id: Mapped[uuid.UUID] = mapped_column(
        sa.ForeignKey("ho_so.thong_tin_trich_xuat.trich_xuat_id", ondelete="CASCADE"),
        nullable=False,
    )
    ky_nang_id: Mapped[uuid.UUID | None] = mapped_column(
        sa.ForeignKey("danh_muc.ky_nang.ky_nang_id")
    )
    ten_tho: Mapped[str] = mapped_column(
        sa.Text, nullable=False,
        comment="Chuỗi đúng như trong CV, giữ lại cả khi chưa khớp được danh mục nào",
    )
    muc_do: Mapped[MucDoKyNang | None] = mapped_column(E_MUC_DO_KY_NANG)
    so_nam_su_dung: Mapped[decimal.Decimal | None] = mapped_column(sa.Numeric(4, 1))
    nguon_trich_xuat: Mapped[NguonTrichXuat] = mapped_column(
        E_NGUON_TRICH_XUAT, nullable=False, server_default=sa.text("'ai_trich_xuat'")
    )
    do_khop_danh_muc: Mapped[decimal.Decimal | None] = mapped_column(
        D_TY_LE, comment="Độ chắc chắn của bước chuẩn hoá tên kỹ năng về danh mục"
    )
    ngay_tao: Mapped[dt.datetime] = ngay_tao()

    trich_xuat: Mapped[ThongTinTrichXuat] = relationship(back_populates="ky_nang")


class NgoaiNguCV(Base):
    __tablename__ = "ngoai_ngu_cv"
    __table_args__ = (
        sa.CheckConstraint("muc_tu_khai BETWEEN 1 AND 6"),
        sa.UniqueConstraint("trich_xuat_id", "ngon_ngu_id"),
        sa.CheckConstraint(
            "ten_chung_chi IS NOT NULL OR muc_tu_khai IS NOT NULL",
            name="ngoai_ngu_co_du_lieu_ck",
        ),
        {"schema": "ho_so"},
    )

    ngoai_ngu_cv_id: Mapped[uuid.UUID] = khoa_chinh()
    trich_xuat_id: Mapped[uuid.UUID] = mapped_column(
        sa.ForeignKey("ho_so.thong_tin_trich_xuat.trich_xuat_id", ondelete="CASCADE"),
        nullable=False,
    )
    ngon_ngu_id: Mapped[uuid.UUID] = mapped_column(
        sa.ForeignKey("danh_muc.ngon_ngu.ngon_ngu_id"), nullable=False
    )
    ten_chung_chi: Mapped[str | None] = mapped_column(sa.Text)
    diem_chung_chi: Mapped[decimal.Decimal | None] = mapped_column(sa.Numeric(6, 2))
    muc_tu_khai: Mapped[int | None] = mapped_column(sa.SmallInteger)
    ngay_cap: Mapped[dt.date | None] = mapped_column(sa.Date)
    ngay_het_han: Mapped[dt.date | None] = mapped_column(sa.Date)

    trich_xuat: Mapped[ThongTinTrichXuat] = relationship(back_populates="ngoai_ngu")
