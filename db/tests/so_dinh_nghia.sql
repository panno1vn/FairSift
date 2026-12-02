-- =====================================================================
-- tests/so_dinh_nghia.sql — In định nghĩa lược đồ thành từng dòng văn bản để so hai database
--
-- Dùng khi viết migration: `alembic check` chỉ thấy bảng và chỉ mục, không thấy hàm, RLS, GRANT, trigger.
-- So bản sao database thật vừa `alembic upgrade` với bản dựng mới (`install.sh --lam-lai`):
--
--   psql -q -d sang_loc_cv_ban_sao -f db/tests/so_dinh_nghia.sql | grep -vE '_20[0-9]{2}_[0-9]{2}\b' > a.txt
--   psql -q -d sang_loc_cv_thu     -f db/tests/so_dinh_nghia.sql | grep -vE '_20[0-9]{2}_[0-9]{2}\b' > b.txt
--   diff b.txt a.txt        # phải rỗng
--
-- grep bỏ các phân mảnh nhật ký theo tháng (audit.nhat_ky_hoat_dong_YYYY_MM): mỗi database tạo theo ngày cài.
-- search_path cố định để tên kiểu luôn in kèm schema; ACL in theo tập (đã sắp xếp) vì thứ tự trong relacl / proacl
-- phụ thuộc thứ tự các lệnh GRANT. Bảng alembic_version không thuộc thiết kế.
-- =====================================================================
SET search_path = pg_catalog;
\pset format unaligned
\pset tuples_only on
WITH sch AS (SELECT unnest(ARRAY['core','danh_muc','ho_so','tuyen_dung','audit']) AS s),
bang AS (SELECT c.oid, n.nspname, c.relname FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
          WHERE n.nspname IN (SELECT s FROM sch) AND NOT c.relispartition AND c.relname <> 'alembic_version'
            AND c.relname !~ '_20[0-9]{2}_[0-9]{2}$')
SELECT 'cot|' || b.nspname || '.' || b.relname || '.' || a.attname || '|' || format_type(a.atttypid, a.atttypmod)
       || '|' || a.attnotnull || '|' || coalesce(pg_get_expr(d.adbin, d.adrelid), '') || '|'
       || coalesce(col_description(b.oid, a.attnum), '')
  FROM bang b JOIN pg_attribute a ON a.attrelid = b.oid AND a.attnum > 0 AND NOT a.attisdropped
  LEFT JOIN pg_attrdef d ON d.adrelid = b.oid AND d.adnum = a.attnum
UNION ALL
SELECT 'rb|' || b.nspname || '.' || b.relname || '|' || k.conname || '|' || pg_get_constraintdef(k.oid)
  FROM bang b JOIN pg_constraint k ON k.conrelid = b.oid
UNION ALL
SELECT 'cm|' || schemaname || '.' || indexname || '|' || indexdef FROM pg_indexes
 WHERE schemaname IN (SELECT s FROM sch) AND tablename <> 'alembic_version' AND tablename !~ '_20[0-9]{2}_[0-9]{2}$'
UNION ALL
SELECT 'rls|' || schemaname || '.' || tablename || '|' || policyname || '|' || roles::text || '|' || cmd || '|'
       || coalesce(qual, '') || '|' || coalesce(with_check, '') FROM pg_policies WHERE schemaname IN (SELECT s FROM sch)
UNION ALL
SELECT 'rls_bat|' || b.nspname || '.' || b.relname || '|' || c.relrowsecurity FROM bang b JOIN pg_class c ON c.oid = b.oid
UNION ALL
SELECT 'ham|' || p.oid::regprocedure || '|' || pg_get_userbyid(p.proowner) || '|' || md5(pg_get_functiondef(p.oid))
       || '|' || coalesce((SELECT string_agg(x, ',' ORDER BY x) FROM unnest(p.proacl::text[]) x), 'NULL')
       || '|' || coalesce(obj_description(p.oid, 'pg_proc'), '')
  FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace WHERE n.nspname IN (SELECT s FROM sch) AND p.prokind = 'f'
UNION ALL
SELECT 'view|' || schemaname || '.' || viewname || '|' || md5(definition) FROM pg_views WHERE schemaname IN (SELECT s FROM sch)
UNION ALL
SELECT 'quyen|' || b.nspname || '.' || b.relname || '|'
       || coalesce((SELECT string_agg(x, ',' ORDER BY x) FROM unnest(c.relacl::text[]) x), '')
  FROM bang b JOIN pg_class c ON c.oid = b.oid
UNION ALL
SELECT 'quyen_cot|' || table_schema || '.' || table_name || '.' || column_name || '|' || grantee || '|' || privilege_type
  FROM information_schema.column_privileges WHERE table_schema IN (SELECT s FROM sch) AND grantee LIKE 'dis_%'
UNION ALL
SELECT 'trg|' || t.tgrelid::regclass || '|' || t.tgname || '|' || pg_get_triggerdef(t.oid)
  FROM pg_trigger t JOIN bang b ON b.oid = t.tgrelid WHERE NOT t.tgisinternal
UNION ALL
SELECT 'enum|' || n.nspname || '.' || t.typname || '|' || string_agg(e.enumlabel, ',' ORDER BY e.enumsortorder)
  FROM pg_type t JOIN pg_enum e ON e.enumtypid = t.oid JOIN pg_namespace n ON n.oid = t.typnamespace
 GROUP BY n.nspname, t.typname
ORDER BY 1;
