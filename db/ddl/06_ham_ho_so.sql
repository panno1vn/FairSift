-- =====================================================================
-- 06_ham_ho_so.sql — Hàm của schema ho_so
-- =====================================================================
SET search_path = core, danh_muc, ho_so, tuyen_dung, audit, public, ext;

-- Tổng số tháng kinh nghiệm của một bản trích xuất, tính cả giai đoạn đang làm.
--
-- SECURITY DEFINER là bắt buộc: hàm này được gọi bên trong view
-- ho_so.v_ho_so_khuyet_danh. View đó chạy bằng quyền của chủ sở hữu, nhưng hàm
-- thì mặc định chạy bằng quyền của người GỌI. Nếu để mặc định thì dịch vụ AI —
-- role duy nhất bắt buộc phải đi qua view khuyết danh — sẽ bị từ chối ngay ở
-- bảng ho_so.kinh_nghiem, tức là view khuyết danh vô dụng với đúng đối tượng
-- mà nó sinh ra để phục vụ.
--
-- Hàm chỉ trả về MỘT con số tổng số tháng, không trả về tên công ty hay chức
-- danh, nên nâng quyền ở đây không làm lộ thêm thông tin nhân thân nào.
CREATE OR REPLACE FUNCTION ho_so.so_thang_kinh_nghiem(p_trich_xuat_id uuid)
RETURNS integer
LANGUAGE sql STABLE
SECURITY DEFINER
SET search_path = ho_so, pg_catalog
AS $$
  SELECT COALESCE(sum(
           GREATEST(0,
             (EXTRACT(YEAR  FROM age(COALESCE(kn.den_thang, CURRENT_DATE), kn.tu_thang)) * 12
            + EXTRACT(MONTH FROM age(COALESCE(kn.den_thang, CURRENT_DATE), kn.tu_thang)))::int)
         ), 0)::int
    FROM ho_so.kinh_nghiem kn
   WHERE kn.trich_xuat_id = p_trich_xuat_id
$$;
