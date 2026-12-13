"""Operator read use cases. Native rules/formatting and canonical auth are reused."""
from datetime import datetime
from sqlalchemy.exc import SQLAlchemyError
from app.config import settings
from app.timbangan import format as fmt,logic,versi
from app.timbangan.security import butuh_akun
from app.timbangan.antrean.presentation.endpoints import actor
from app.timbangan.antrean.presentation.controllers import scope
from app.timbangan.antrean.business.services import SesiBerubah
from app.timbangan.antrean.business.use_cases import konteks
from app.timbangan.web import ARAH_LABEL
from app.timbangan.logic import STATUS_LABEL
from app.timbangan.models import TIKET_TERBUKA,TIKET_SELESAI,TIKET_DITUTUP_PAKSA
from .riwayat_model import model_daftar

async def baca_riwayat(request,akun,db):
    expected=scope(request,actor(akun));given=request.headers.get("x-teraflow-scope")
    if given and given!=expected:raise SesiBerubah("Sesi berubah. Muat ulang riwayat.")
    error=None;ctx=None;reader="native"
    try:ctx,reader=await model_daftar(request,akun,db)
    except SQLAlchemyError as exc:error=exc
    # A role/tenant revocation wins over both a successful reader and a failed one.
    current=await butuh_akun(request)
    if scope(request,actor(current))!=expected:raise SesiBerubah("Sesi berubah. Muat ulang riwayat.")
    if error is not None:raise error
    f=ctx['f'];rows=[]
    for b in ctx['baris']:
        t=b.trx;aktif=t.status_transaksi!='VOID';selesai=t.status_tiket==TIKET_SELESAI
        sementara=aktif and t.status_tiket==TIKET_TERBUKA
        berat=t.timbang1_kg if sementara and t.partai else t.berat_barang_kg
        digit=3 if t.partai else 0
        if sementara and t.partai:digit=3
        status=('Batal' if not aktif else 'Ditutup tanpa timbang kedua' if t.status_tiket==TIKET_DITUTUP_PAKSA else ('Partai terbuka' if t.partai else 'Timbang kedua') if sementara else 'Selesai')
        periksa=ctx['pemeriksaan'].get(t.id)
        rows.append(dict(id=t.id,kode=t.kode,nomor_polisi=t.nomor_polisi,pihak_tampil=b.pihak_tampil,
            jenis_tampil=ctx['NAMA_JENIS'].get(t.jenis_kode,t.jenis_kode),arah_tampil=ARAH_LABEL.get(t.arah,t.arah.lower()),
            jasa=bool(t.jasa),partai=bool(t.partai),langkah=len(t.penimbangan) if t.partai else 0,
            tanggal_tampil=fmt.tgl(t.tanggal,True),jam_tampil=fmt.jam(t.timbang2_waktu or t.timbang1_waktu or t.created_at),
            berat_tampil=fmt.angka(berat,digit) if berat is not None else None,sementara=sementara,
            selisih_tampil=fmt.kg_tanda(t.selisih_kg,1) if selesai and t.selisih_kg is not None else None,
            warn=t.status_kontrol in ('PERLU_PEMERIKSAAN','INVESTIGASI','KURANG','KELEBIHAN'),
            status_tampil=status,status_tone='netral' if not aktif or not selesai else 'aman',
            kontrol_tampil=STATUS_LABEL.get(t.status_kontrol,t.status_kontrol or 'belum tersedia'),
            pemeriksaan_tampil=('selesai' if periksa=='SELESAI' else 'dibuka') if periksa else None,
            can_print=aktif and selesai,lanjut=('partai' if t.partai else 'truk') if sementara else None))
    old=ctx['pencarian_lama'];v=await versi.info()
    return {**konteks(actor(current),scope=expected,zona=settings.app_timezone,versi=v['versi']),
        'perangkat':current.perangkat_kode or '—','skema':{k:v[k] for k in ('keadaan','revisi','head')} if current.is_admin else None,
        'can_csv':current.is_admin,'can_delete':current.is_super,
        'filter':{k:str(value or '') for k,value in dict(dari=f.dari.isoformat(),sampai=f.sampai.isoformat(),arah=ctx['arah_pilih'],jenis=f.jenis_kode,status=f.status_kontrol,tiket=f.status_tiket,cari=f.cari).items()},
        'pagination':dict(hal=ctx['halaman'],per_halaman=ctx['per_halaman'],total=ctx['total'],jumlah_halaman=ctx['jumlah_halaman']),
        'context':ctx['konteks_daftar'],'periode_tampil':fmt.tgl(f.dari,True)+' – '+fmt.tgl(f.sampai,True),
        'jenis':[dict(kode=j.kode,nama=j.nama,status=j.status) for j in ctx['jenis']],
        'status_choices':[dict(kode=k,nama=n)for k,n in STATUS_LABEL.items()],
        'rows':rows,'belum_ada':ctx['belum_ada'],
        'pencarian_lama':dict(dari=old['dari'].isoformat(),sampai=old['sampai'].isoformat(),dari_tampil=fmt.tgl(old['dari'],True),sampai_tampil=fmt.tgl(old['sampai'],True)) if old else None},reader

async def baca_truk(request,akun,halaman,batas,q,kegiatan):
    from app.timbangan.antrean.business.services import Filter,lengkapi_nama,FilterTidakSah
    from app.timbangan.antrean.persistence.repositories import Truk
    try:
        page=max(1,int(halaman or 1));size=int(batas or 20)
    except (ValueError,TypeError):raise FilterTidakSah("Ukuran atau halaman tidak sah.")
    if size not in (10,20,50,100):size=20
    # Native search has no artificial 200-character truncation.
    from app.timbangan.antrean.business.services import TrukFilter
    f=TrukFilter(min(page,2**31-1),size,q.strip()).validasi()
    expected=scope(request,actor(akun));given=request.headers.get('x-teraflow-scope')
    if given and given!=expected:raise SesiBerubah("Sesi berubah. Muat ulang Tiket Aktif.")
    data=None;failure=None;reader='native'
    try:data,reader,names=await Truk().daftar(actor(akun),f,kegiatan)
    except SQLAlchemyError as exc:failure=exc
    current=await butuh_akun(request)
    if scope(request,actor(current))!=expected:raise SesiBerubah("Sesi berubah. Muat ulang Tiket Aktif.")
    if failure is not None:raise failure
    labels={**ARAH_LABEL,'JASA':'Barang masuk jasa · Titipan jasa giling'}
    idle=set(data.pop('menganggur'));choices=data.pop('pilihan_kegiatan')
    data=lengkapi_nama(data,names,labels)
    for row in data['baris']:
        row['lama']=row['id'] in idle
        row['waktu_tampil']=fmt.tgl_jam(datetime.fromisoformat(row['waktu']))
    v=await versi.info()
    return {**konteks(actor(current),scope=expected,zona=settings.app_timezone,versi=v['versi']),
        **data,'filter':{'q':f.cari,'kegiatan':kegiatan,'batas':size},
        'pilihan_kegiatan':[{'kode':key,'label':labels.get(key,key.lower())} for key in choices]},reader
