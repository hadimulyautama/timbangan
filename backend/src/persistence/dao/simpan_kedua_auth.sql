SELECT jsonb_build_object(
 'profile',to_jsonb(a)-'password_hash',
 'account',(SELECT to_jsonb(p)-'password_hash' FROM produksi_akun p WHERE p.id=a.akun_id),
 'user',(SELECT to_jsonb(u) FROM users u WHERE u.id=a.user_id),
 'membership',(SELECT coalesce(jsonb_agg(to_jsonb(m) ORDER BY m.user_id),'[]'::jsonb) FROM hmu_company_memberships m WHERE m.company_id=$2 AND m.user_id=a.user_id),
 'product',(SELECT coalesce(jsonb_agg(to_jsonb(p) ORDER BY p.produk),'[]'::jsonb) FROM hmu_company_products p WHERE p.company_id=$2),
 'access',(SELECT coalesce(jsonb_agg(to_jsonb(p) ORDER BY p.produk),'[]'::jsonb) FROM hmu_member_products p WHERE p.company_id=$2 AND p.user_id=a.user_id))::text
 FROM timbangan_akun a WHERE a.id=$1;
