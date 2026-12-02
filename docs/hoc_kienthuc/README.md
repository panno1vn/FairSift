# Học kiến thức: chạy mô hình ngôn ngữ tại chỗ

Lộ trình khoảng 1 ngày, đủ để làm kế hoạch trong
[`docs/ke-hoach-du-lieu-local.md`](../ke-hoach-du-lieu-local.md). Không cần học lý
thuyết transformer hay fine-tune — dự án chỉ **chạy và gọi** mô hình.

Máy chạy: máy chủ Linux, GPU 4 GB VRAM, 32 GB RAM. Mô hình: `qwen3.5:4b-q4_K_M`
(dự phòng `qwen3:4b-instruct-2507`).

## Buổi 1 – Ollama (bắt buộc, ~2 giờ)

Ollama là phần mềm dự án dùng để chạy mô hình.

- Tài liệu chính thức: <https://docs.ollama.com>. Đọc 4 phần: *Quickstart*, *Linux*,
  *FAQ*, *API*.
- Mã nguồn và các issue hay gặp: <https://github.com/ollama/ollama>.

Tự làm theo trên máy chủ:

```bash
curl -fsSL https://ollama.com/install.sh | sh     # cài, tự tạo dịch vụ systemd
ollama pull qwen3.5:4b-q4_K_M
ollama run qwen3.5:4b-q4_K_M --think=false "Viết 3 kỹ năng của lập trình viên Python"
ollama ps                                          # xem có 100% GPU không
nvidia-smi                                         # xem VRAM đã dùng
journalctl -u ollama -f                            # xem log khi có lỗi
```

Phần FAQ trả lời mấy câu bạn sẽ gặp: đặt `OLLAMA_HOST`, `OLLAMA_NUM_PARALLEL`,
`OLLAMA_KEEP_ALIVE` bằng `systemctl edit ollama`, và cách kiểm tra mô hình chạy trên
GPU hay CPU.

## Buổi 2 – Gọi Ollama từ Python (~2 giờ)

Đây là phần script dựng dữ liệu cần dùng.

- Trang *API* trong tài liệu: endpoint `/api/chat`, các tham số `options`
  (`temperature`, `num_ctx`, `seed`), `format` (ép JSON theo schema) và `think`.
- Thư viện Python chính thức: <https://github.com/ollama/ollama-python>.

**Bài tập:** viết một script khoảng 20 dòng, gửi một đoạn văn bản vào, nhận về JSON
`{"ky_nang": [...]}` đúng schema.

## Buổi 3 – Lượng tử hoá và VRAM (~1 giờ)

Để hiểu vì sao 4 GB VRAM chạy được mô hình 4B.

- Hướng dẫn chạy Qwen3.5 tại chỗ, có bảng lượng tử hoá và thông số khuyến nghị:
  <https://unsloth.ai/docs/models/qwen3.5>.
- Định dạng GGUF và các mức `Q4_K_M`, `Q8_0`: <https://huggingface.co/docs/hub/gguf>.
- Cách ước tính VRAM cần dùng: trọng số mô hình + bộ nhớ đệm KV (tăng theo `num_ctx`
  và số yêu cầu song song) + khoảng 0,5 GB cho CUDA.

## Buổi 4 – llama.cpp (tuỳ chọn)

Đây là phần lõi chạy bên dưới Ollama. Nên biết khi cần chỉnh sâu, ví dụ chọn đúng số
lớp đặt lên GPU (`-ngl`).

- <https://github.com/ggml-org/llama.cpp>: đọc README và phần `llama-server`.

## Những gì cần nắm chắc

| Khái niệm | Vì sao cần cho dự án |
|---|---|
| `num_ctx` | Đặt thấp quá thì CV dài bị cắt mà không báo lỗi. Đặt cao quá thì tràn VRAM |
| `format` (JSON schema) | Bước 2, bước 3 và bước 6 đều cần đầu ra đúng JSON |
| `temperature`, `seed` | Gán nhãn cần kết quả lặp lại được |
| `think: false` | Nếu quên thì chậm gấp nhiều lần và JSON lẫn khối suy nghĩ |
| `OLLAMA_HOST=127.0.0.1` + `ssh -L` | Ollama không có mật khẩu, không được mở cổng ra ngoài |

Học xong buổi 2 là đủ để bắt tay làm bước 0 trong kế hoạch.
