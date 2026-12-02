-- =====================================================================
-- 09_phan_manh.sql — Phân mảnh của audit.nhat_ky_hoat_dong
--
-- SQLAlchemy mô tả được bảng cha (PARTITION BY RANGE) nhưng không mô tả
-- được từng phân mảnh con, nên phần này giữ ở dạng SQL thuần.
-- =====================================================================
SET search_path = core, danh_muc, ho_so, tuyen_dung, audit, public, ext;

-- Phân mảnh mặc định: hứng mọi bản ghi rơi ngoài các tháng đã tạo, để không
-- bao giờ mất nhật ký vì quên tạo phân mảnh.
CREATE TABLE audit.nhat_ky_hoat_dong_mac_dinh
  PARTITION OF audit.nhat_ky_hoat_dong DEFAULT;

-- Hàm tạo phân mảnh cho một tháng bất kỳ; gọi định kỳ bằng cron/pg_cron.
CREATE OR REPLACE FUNCTION audit.tao_phan_manh_thang(p_thang date)
RETURNS text
LANGUAGE plpgsql
SET search_path = audit, pg_catalog
AS $$
DECLARE
  v_dau  date := date_trunc('month', p_thang)::date;
  v_cuoi date := (date_trunc('month', p_thang) + interval '1 month')::date;
  v_ten  text := format('nhat_ky_hoat_dong_%s', to_char(v_dau, 'YYYY_MM'));
BEGIN
  IF EXISTS (SELECT 1 FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
              WHERE n.nspname = 'audit' AND c.relname = v_ten) THEN
    RETURN v_ten || ' (đã có)';
  END IF;
  EXECUTE format(
    'CREATE TABLE audit.%I PARTITION OF audit.nhat_ky_hoat_dong FOR VALUES FROM (%L) TO (%L)',
    v_ten, v_dau, v_cuoi);
  EXECUTE format('ALTER TABLE audit.%I OWNER TO dis_owner', v_ten);
  RETURN v_ten;
END $$;

COMMENT ON FUNCTION audit.tao_phan_manh_thang(date) IS
  'Tạo phân mảnh nhật ký cho một tháng; nên chạy trước ngày 25 hằng tháng cho tháng kế tiếp';

-- Tạo sẵn phân mảnh cho tháng này và 2 tháng tới.
SELECT audit.tao_phan_manh_thang((CURRENT_DATE + (n || ' month')::interval)::date)
  FROM generate_series(0, 2) AS n;

