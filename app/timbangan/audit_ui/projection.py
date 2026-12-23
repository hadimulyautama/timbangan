"""Hanya teks yang memang ditampilkan HTML; JSON audit mentah tidak diteruskan."""
from app.timbangan import format as fmt

def proyeksi(b):
    f=b["f"]
    saring=dict(dari=fmt.iso(f.dari),sampai=fmt.iso(f.sampai),aksi=f.aksi or "",
                oleh=str(f.akun_id) if f.akun_id else "",cari=f.cari or "")
    rows=[]
    for j in b["baris"]:
        entitas=("—" if j.entitas_id==str(j.akun_id) else b["nama_akun"].get(j.entitas_id,j.entitas_id)) if j.entitas=="akun" else (j.entitas_id or "—")
        rows.append(dict(id=j.id,waktu=fmt.tgl_jam(j.waktu),oleh=j.akun_nama or "—",
            penanda="sistem" if j.akun_nama=="perbaikan sistem" else "akun dihapus" if j.akun_nama and not j.akun_id else None,
            aksi=j.aksi,nada="bahaya" if j.aksi.startswith("HAPUS") or j.aksi=="VOID" else "hati" if j.aksi in ("KOREKSI","TUTUP_PAKSA","UBAH_AKUN","UBAH_STATUS_AKUN","UBAH_SETELAN") else "netral",
            objek=entitas,ringkasan=j.ringkasan,perangkat=j.perangkat_kode,ip=j.ip,
            sebelum=[dict(label=k or "nilai",nilai=v) for k,v in fmt.audit_nilai(j.nilai_sebelum)],
            sesudah=[dict(label=k or "nilai",nilai=v) for k,v in fmt.audit_nilai(j.nilai_sesudah)]))
    return dict(filter=saring,halaman=b["halaman"],per_halaman=b["per_halaman"],total=b["total"],
        baris=rows,aksi_ada=b["aksi_ada"],orang=[dict(id=o.id,nama=o.nama+(" · nonaktif" if o.status!="aktif" else "")) for o in b["orang"]],
        sebelumnya=b["sebelumnya"],berikutnya=b["berikutnya"],
        kembali=b["kembali"])
