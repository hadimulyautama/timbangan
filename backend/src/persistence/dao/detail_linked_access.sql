-- Mirror the established local product policy; Native still validates before/after.
WITH a AS(SELECT a.*,u.role AS user_role,u.status AS user_status,p.status AS account_status,p.user_id AS account_user_id,p.token_version AS account_version,
 c.aktif AS company_active,cp.aktif AS product_active,cp.warisan,
 g.aktif AS grant_active,g.peran AS product_role,m.aktif AS member_active,
 EXISTS(SELECT 1 FROM hmu_company_memberships x WHERE x.user_id=a.user_id AND x.company_id<>$2)AS foreign_member
 FROM timbangan_akun a LEFT JOIN users u ON u.id=a.user_id LEFT JOIN produksi_akun p ON p.id=a.akun_id
 LEFT JOIN hmu_companies c ON c.id=$2
 LEFT JOIN hmu_company_products cp ON cp.company_id=$2 AND cp.produk='teraflow'
 LEFT JOIN hmu_member_products g ON g.company_id=$2 AND g.user_id=a.user_id AND g.produk='teraflow'
 LEFT JOIN hmu_company_memberships m ON m.company_id=$2 AND m.user_id=a.user_id
 WHERE a.id=$1 AND a.status='aktif')
SELECT token_version,
 CASE WHEN company_active AND product_active AND (akun_id IS NULL OR (account_status='aktif' AND account_user_id=user_id)) THEN
 CASE WHEN user_id IS NULL THEN CASE WHEN warisan THEN CASE upper(trim(role))WHEN 'SUPERADMIN'THEN 'SUPERADMIN'WHEN 'ADMIN'THEN 'ADMIN'ELSE 'PETUGAS'END END
 WHEN lower(user_status)='aktif' THEN
 CASE WHEN lower(trim(user_role))='superadmin'THEN 'SUPERADMIN'
 WHEN grant_active IS NOT NULL THEN CASE WHEN grant_active AND member_active AND product_role IN('operator','admin')THEN CASE product_role WHEN 'admin'THEN 'ADMIN'ELSE 'PETUGAS'END END
 WHEN warisan AND coalesce(member_active,true) AND NOT foreign_member THEN
 CASE WHEN akun_id IS NOT NULL THEN CASE lower(trim(user_role))WHEN 'admin'THEN 'ADMIN'WHEN 'operator'THEN 'PETUGAS'END
 ELSE CASE upper(trim(role))WHEN 'ADMIN'THEN 'ADMIN'WHEN 'PETUGAS'THEN 'PETUGAS'END END END END END AS effective_role,
 jsonb_build_object('akun_id',id,'token_version',token_version,'actor_id',akun_id,'actor_version',account_version)::text AS who
FROM a
