"""Owned DB fault-injection gates; Native schema/stock not migrated."""
import os,json,asyncpg
import supplier_effective_entry as S
from app.timbangan.detail.persistence import linked_rust as LR
from linked_readers_probe import actor
async def run():
 from app.timbangan.models import TimbanganTransaksi
 result=[]
 def rec(case,**kw):result.append(dict(case=case,**kw))
 tid=await S.B.ticket(arah='TRANSFER',jenis_kode='TRANSFER',pengiriman_pk_id=991,lintasan_transfer=dict(versi=1,asal=dict(nama='Gudang sumber sintetis'),tujuan=dict(nama='Gudang tujuan sintetis'),_pengiriman_pk=dict(id=991,total=None,items=[])))
 a=await actor();good=await LR.read('pk',tid,a);assert good is not None and good.pop('_reader')=='laravel-rust'and good['state']=='detail'
 before=await S.all_state()
 # Raw owner connection is only to mutate/restore this disposable fixture.
 # It cannot be replaced with a production URL or used by runtime code.
 url=os.environ['DATABASE_URL'].replace('postgresql+asyncpg://','postgresql://');assert '@127.0.0.1:55439/uji_save_'in url
 db=await asyncpg.connect(url)
 try:
  old=await db.fetchval("SELECT nilai FROM setelan_pabrik WHERE kunci='ruang_data_perusahaan'")
  try:
   await db.execute("UPDATE setelan_pabrik SET nilai=$1 WHERE kunci='ruang_data_perusahaan'",json.dumps(dict(json.loads(old),company_id=83-S.C)))
   raise AssertionError('Immutable DB identity changed')
  except asyncpg.RaiseError:pass
  assert await db.fetchval("SELECT nilai FROM setelan_pabrik WHERE kunci='ruang_data_perusahaan'")==old
  rec('canonical-database-identity-trigger-remains-immutable')
  prior={k:os.environ[k]for k in('HMU_COMPANY_ID','HMU_RUANG_DATA')}
  await S.rr.tutup()
  try:
   os.environ['HMU_COMPANY_ID']=str(83-S.C);os.environ['HMU_RUANG_DATA']=f'00000000-0000-4000-8000-{83-S.C:012}';await S.rr.mulai();assert S.rr._KEMAMPUAN.get('detail_tertaut_v1')is True
   assert await LR.read('pk',tid,a)is None
  finally:
   await S.rr.tutup();os.environ.update(prior);await S.rr.mulai()
  rec('Rust-denies-database-room-mismatch-before-ticket')
  try:
   await db.execute('UPDATE timbangan_akun SET token_version=token_version+1 WHERE id=$1',a.id);assert await LR.read('pk',tid,a)is None
  finally:await db.execute('UPDATE timbangan_akun SET token_version=$1 WHERE id=$2',a.token_version,a.id)
  rec('Rust-denies-stale-local-profile-version')
  for table,where,args in [('hmu_company_memberships','company_id=$1 AND user_id=1',[S.C]),('hmu_company_products',"company_id=$1 AND produk='teraflow'",[S.C]),('hmu_companies','id=$1',[S.C])]:
   try:
    await db.execute('UPDATE '+table+' SET aktif=false WHERE '+where,*args);assert await LR.read('pk',tid,a)is None
   finally:await db.execute('UPDATE '+table+' SET aktif=true WHERE '+where,*args)
   rec('Rust-denies-revoked-local-company-product-membership',table=table)
 finally:await db.close()
 assert await S.all_state()==before;rec('owned-fault-fixture-fully-restored-all-business-tables-identical',tables=len(before))
 assert(await LR.read('pk',tid,a))['_reader']=='laravel-rust';rec('read-recovers-after-authority-restored-with-same-ticket')
 (S.OUT/f'linked-fences-{S.C}.json').write_text(json.dumps(result,indent=2))
 return result
