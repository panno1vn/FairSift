"""Backend của hệ thống sàng lọc CV (Đề tài 70).

Hai tiến trình dùng chung package này:

- ``sang_loc.api``    — REST API (FastAPI), chạy bằng ``uvicorn sang_loc.api.ung_dung:app``.
- ``sang_loc.worker`` — dịch vụ AI chạy nền: bóc tách CV, trích xuất, chấm điểm hai nguồn.

Cả hai kết nối cơ sở dữ liệu bằng ``dis_app`` và ``SET LOCAL ROLE`` theo từng giao dịch
(``sang_loc.csdl``). Không có đường nào gọi dịch vụ AI bên ngoài.
"""

__version__ = "0.1.0"
