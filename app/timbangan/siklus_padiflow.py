"""Adapter to canonical PadiFlow authority v2, internal contract2.

Native local retry/preview and peer frame hash are separate versions.
Only this adapter knows the peer wire shape. No stock writes here.
"""
from sqlalchemy import select
from app import database
from app.timbangan import service,klien_produksi

async def raw(cycle,who):
    return await klien_produksi._minta('GET',f'/internal/pengiriman/v2/siklus/{cycle}/muatan',operator_akun_id=who['actor_id'],operator_versi=who['actor_version'])

async def read(cycle,who,*,actual):
    from app.timbangan import siklus_pengiriman as local
    from app.timbangan.models import TimbanganSiklusPengiriman as Binding
    r=await raw(cycle,who)
    if not isinstance(r,dict)or r.get('contract')!=2 or r.get('siklus_id')!=cycle or type(r.get('versi_sumber'))is not int or r['versi_sumber']<0:raise local.Konflik('Kontrak identitas siklus PadiFlow berbeda.')
    ready=r.get('muatan_siklus_sah')is True
    if actual and not ready:raise local.Konflik('Catatan barang dimuat PadiFlow belum dikonfirmasi; acuan normatif belum tersedia.')
    src=r.get('sumber') if ready else None
    ident=dict(company_id=local.company(),siklus_id=cycle,perintah_id=r['perintah_id'],kode_perintah=None,kiriman_id=None,pelanggan_id=None)
    native=None
    if src:
        if src.get('contract')!=2 or src.get('company_id')!=local.company()or src.get('siklus_id')!=cycle or src.get('perintah_id')!=r['perintah_id']or src.get('otoritas_tara')!='teraflow_tersimpan':raise local.Konflik('Otoritas sumber atau tara berbeda.')
        recipients=src.get('penerima',[])
        lookup={p['perintah_id']:p for p in recipients}
        if not recipients or len(lookup)!=len(recipients)or r['perintah_id']not in lookup:raise local.Konflik('Identitas seluruh penerima sumber belum sah.')
        p=lookup[r['perintah_id']];ident.update(kode_perintah=p['kode_perintah'],kiriman_id=src['kiriman_id'],pelanggan_id=p['pelanggan_id']if len(recipients)==1 else None,penerima_ids=sorted([[p['perintah_id'],p['pelanggan_id']]for p in recipients]))
        async with database.SessionLocal()as db:
            b=await db.get(Binding,(local.company(),cycle));t=(await service.ambil_transaksi(db,b.transaksi_id)).trx if b and b.transaksi_id else None
            physical={}
            if t and t.pengiriman_snapshot:
                old=t.pengiriman_snapshot.get('muatan',[])
                if len(old)!=len(t.muatan):raise local.Konflik('Pemetaan muatan fisik tersimpan belum sah.')
                physical={m['outgoing_item_id']:row for m,row in zip(old,t.muatan)}
            rows=[]
            for item in src.get('muatan',[]):
                if item.get('jenis_kode')!='BERAS' or item['perintah_id']not in lookup:raise local.Konflik('Item di luar irisan beras reguler.')
                if t and t.pengiriman_snapshot:
                    old=physical.get(item['item_id']);tare=float(old.tara_per_karung_kg)if old else 0
                else:
                    rule=await service.aturan_untuk(db,item['jenis_kode']);tare,_=await service.tara_disarankan(db,supplier_id=None,aturan=rule)
                rows.append(dict(**lookup[item['perintah_id']],outgoing_item_id=item['item_id'],jenis_kode=item['jenis_kode'],nama='Beras',berat_kg=item['berat_kg'],jumlah_karung=item['jumlah_karung'],tara_per_karung_kg=str(tare),satuan='karung',jumlah=item['jumlah_karung'],kualitas_id=item.get('std_id'),merek_produk_id=item.get('merek_produk_id'),packaging_material_id=item.get('packaging_material_id'),package_size_id=item.get('package_size_id')))
        native=dict(kiriman_id=src['kiriman_id'],kode_perintah=p['kode_perintah'],pelanggan=p['pelanggan']if len(recipients)==1 else'Kiriman bersama',nomor_polisi=src['nomor_polisi'],sidik_sumber=r['sidik_sumber'],siklus_id=cycle,versi_sumber=r['versi_sumber'],penerima=recipients,muatan=rows)
    return dict(contract=2,**ident,tiket_id=r.get('tiket_id'),versi_sumber=r['versi_sumber'],sidik_sumber=r.get('sidik_sumber'),status='dimuat'if ready else'memuat',sumber=native)

async def prepare(body,who):
    from app.timbangan import siklus_pengiriman as local
    r=await raw(body['siklus_id'],who)
    if r.get('contract')!=2 or r.get('siklus_id')!=body['siklus_id']or r.get('tiket_id')!=body['tiket_id']or r.get('versi_sumber')!=body['versi_sumber']or r.get('sidik_sumber')!=body['sidik_sumber']or r.get('muatan_siklus_sah')is not True:raise local.Konflik('Verifikasi tertunda: sumber berubah setelah commit lokal.')
    frame=r.get('versi_tiket')
    if not isinstance(frame,str)or len(frame)!=64 or any(c not in'0123456789abcdef'for c in frame):raise local.Konflik('Frame tiket PadiFlow belum tersedia.')
    return frame

async def ack(body,who):
    payload={k:body[k]for k in('kunci','tiket_id','versi_sumber','sidik_sumber')};payload['versi_tiket']=body['versi_tiket_peer']
    r=await klien_produksi._minta('POST',f"/internal/pengiriman/v2/siklus/{body['siklus_id']}/konfirmasi",operator_akun_id=who['actor_id'],operator_versi=who['actor_version'],body=payload)
    # The immutable receipt is historical; only CURRENT top-level state may
    # confirm this frame/source. Never turn green from receipt.selaras alone.
    valid=(r.get('contract')==2 and r.get('siklus_id')==body['siklus_id']and r.get('tiket_id')==body['tiket_id']and r.get('versi_sumber')==body['versi_sumber']and r.get('sidik_sumber')==body['sidik_sumber']and r.get('versi_tiket')==body['versi_tiket_peer']and r.get('status')=='selaras'and r.get('muatan_siklus_sah')is True)
    return {**body,'selesai':valid}
