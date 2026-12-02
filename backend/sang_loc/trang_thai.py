"""Chuyển trạng thái được phép — đúng các mũi tên của Hình 10 và Hình 11 trong báo cáo.

Nhãn lấy từ ``db/models/kieu.py``. Bảng này dùng ở API (trả 409 rõ ràng) và được trigger
``tuyen_dung.kiem_tra_chuyen_trang_thai_don()`` lặp lại ở database (migration 0007), để code
gọi sai hay ai đó nối thẳng vào database cũng không đi được mũi tên không có trên sơ đồ.

Nguyên tắc xuyên suốt: **AI chỉ đề xuất điểm và thứ hạng, không tự động loại ứng viên** —
dịch vụ AI chỉ có ba mũi tên ``moi_nop → dang_sang_loc → da_cham_diem / can_kiem_tra_tay``.
"""
from __future__ import annotations

# ---------------------------------------------------------------- đơn ứng tuyển (Hình 10)
#: Trạng thái còn đang xử lý: ứng viên tự rút được từ bất kỳ trạng thái nào trong số này.
DON_DANG_XU_LY = ("moi_nop", "dang_sang_loc", "da_cham_diem", "can_kiem_tra_tay",
                  "vao_vong_phong_van", "da_phong_van")

CHUYEN_DON_AI = {
    "moi_nop": {"dang_sang_loc"},
    "dang_sang_loc": {"da_cham_diem", "can_kiem_tra_tay"},
}
CHUYEN_DON_CHUYEN_VIEN = {
    "da_cham_diem": {"vao_vong_phong_van", "khong_trung_tuyen"},
    # Bổ sung thông tin thiếu rồi chấm lại (mũi tên can_kiem_tra_tay → da_cham_diem đi qua
    # dang_sang_loc, vì điểm phải do bước chấm sinh ra chứ không do người gõ).
    "can_kiem_tra_tay": {"dang_sang_loc"},
    "vao_vong_phong_van": {"da_phong_van", "khong_phan_hoi"},
    # Không mũi tên nào rời da_phong_van (0019): kết quả sau phỏng vấn là quyết định của trưởng bộ phận.
    "trung_tuyen": {"ung_vien_tu_choi"},
}
#: Trưởng bộ phận làm được mọi việc của chuyên viên, cộng ra quyết định tuyển. Hai mũi tên rời da_phong_van chỉ đi qua
#: ``POST /don/{id}/quyet-dinh`` — trigger đòi dòng quyet_dinh_tuyen_dung cùng kết quả.
CHUYEN_DON_TRUONG_BO_PHAN = {**CHUYEN_DON_CHUYEN_VIEN,
                             "da_phong_van": {"trung_tuyen", "khong_trung_tuyen"}}
CHUYEN_DON_UNG_VIEN = {**{t: {"rut_ho_so"} for t in DON_DANG_XU_LY},
                       "trung_tuyen": {"ung_vien_tu_choi"}}

CHUYEN_DON = {
    "dis_dich_vu_ai": CHUYEN_DON_AI,
    "dis_tuyen_dung": CHUYEN_DON_CHUYEN_VIEN,
    "dis_truong_bo_phan": CHUYEN_DON_TRUONG_BO_PHAN,
    "dis_ung_vien": CHUYEN_DON_UNG_VIEN,
}


def duoc_chuyen_don(role: str, tu: str, den: str) -> bool:
    return den in CHUYEN_DON.get(role, {}).get(tu, set())


# ----------------------------------------------------------- vị trí tuyển dụng (Hình 11)
CHUYEN_VI_TRI = {
    "dis_tuyen_dung": {
        "nhap": {"cho_duyet"},
        "bi_tu_choi": {"nhap"},
        "dang_dang": {"tam_dung", "da_dong"},
        "tam_dung": {"dang_dang", "da_dong"},
    },
    "dis_truong_bo_phan": {
        "cho_duyet": {"dang_dang", "bi_tu_choi"},
        "dang_dang": {"tam_dung", "da_dong"},
        "tam_dung": {"dang_dang", "da_dong"},
    },
}


def duoc_chuyen_vi_tri(role: str, tu: str, den: str) -> bool:
    return den in CHUYEN_VI_TRI.get(role, {}).get(tu, set())


# ------------------------------------------------------------- lịch phỏng vấn (Hình 11, 0012)
#: Trigger ``tuyen_dung.kiem_tra_trang_thai_lich()`` lặp lại đúng bảng này. Chuyên viên: gửi thư mời
#: (da_len_lich → cho_xac_nhan), ghi nhận xác nhận ứng viên báo qua điện thoại, mở lại để đổi giờ (→ doi_lich →
#: da_len_lich), đánh dấu xong / vắng, huỷ trước khi buổi phỏng vấn diễn ra. Ứng viên chỉ xác nhận hoặc xin đổi.
#: Trưởng bộ phận không sửa lịch — họ là người phỏng vấn, viết phiếu đánh giá.
LICH_CON_HIEU_LUC = ("da_len_lich", "cho_xac_nhan", "da_xac_nhan", "doi_lich")
CHUYEN_LICH = {
    "dis_tuyen_dung": {
        "da_len_lich": {"cho_xac_nhan", "da_huy"},
        "cho_xac_nhan": {"da_xac_nhan", "doi_lich", "da_huy"},
        "da_xac_nhan": {"doi_lich", "hoan_thanh", "ung_vien_vang", "da_huy"},
        "doi_lich": {"da_len_lich", "da_huy"},
    },
    "dis_ung_vien": {
        "cho_xac_nhan": {"da_xac_nhan", "doi_lich"},
        "da_xac_nhan": {"doi_lich"},
    },
}


def duoc_chuyen_lich(role: str, tu: str, den: str) -> bool:
    return den in CHUYEN_LICH.get(role, {}).get(tu, set())
