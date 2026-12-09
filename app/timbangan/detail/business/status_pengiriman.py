"""Validasi kontrak pemilik data. Tidak menghitung ulang status pengiriman."""
from dataclasses import dataclass
from datetime import datetime

class StatusTakTersedia(Exception):
    pass

class StatusDilarang(StatusTakTersedia):
    pass

@dataclass(frozen=True)
class IdentitasStatus:
    akun_bersama_id: int
    versi_sesi: int
    lihat: str | None = None

    def sah(self):
        return all(type(v) is int and 1 <= v <= 2147483647 for v in (self.akun_bersama_id,self.versi_sesi))

def baca_payload(data,ident):
    """Hanya field dan tautan yang diizinkan kontrak; fail-closed bila berbeda."""
    if not isinstance(data,dict) or set(data)!={'contract','tiket_id','kode','alasan','perintah','checked_at'}:raise ValueError('Kontrak status berbeda')
    if type(data['contract']) is not int or data['contract']!=1 or type(data['tiket_id']) is not int or data['tiket_id']!=ident:raise ValueError('Referensi status berbeda')
    kode,alasan,rows=data['kode'],data['alasan'],data['perintah']
    if kode not in ('belum','menunggu','terverifikasi','tidak_pasti') or alasan not in (None,'skema_belum_siap','batas_baca','tautan_ambigu','status_tidak_dikenal'):raise ValueError('Status tidak dikenal')
    if (kode=='tidak_pasti')!=(alasan is not None):raise ValueError('Alasan status berbeda')
    if not isinstance(rows,list) or len(rows)>1000 or ((kode in ('belum','tidak_pasti'))!= (len(rows)==0)):raise ValueError('Baris status berbeda')
    previous=0
    for row in rows:
        if not isinstance(row,dict) or set(row)!={'id','kode','status','href'}:raise ValueError('Field perintah berbeda')
        if type(row['id']) is not int or not previous<row['id']<=2147483647 or not isinstance(row['kode'],str):raise ValueError('Identitas perintah berbeda')
        previous=row['id']
        if row['status'] not in ('perintah','dimuat','selesai') or row['href']!=f"/barang-keluar/{row['id']}":raise ValueError('Tautan/status perintah berbeda')
    if kode=='terverifikasi' and any(r['status']!='selesai' for r in rows):raise ValueError('Verifikasi belum lengkap')
    if kode=='menunggu' and all(r['status']=='selesai' for r in rows):raise ValueError('Status menunggu berbeda')
    if not isinstance(data['checked_at'],str):raise ValueError('Waktu status tidak ada')
    checked=datetime.fromisoformat(data['checked_at'])
    if checked.tzinfo is None or checked.utcoffset() is None:raise ValueError('Zona waktu status tidak ada')
    return {**data,'perintah':[dict(r) for r in rows]}
