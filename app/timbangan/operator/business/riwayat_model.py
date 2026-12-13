"""Canonical Riwayat read model, shared by Native and React adapters.
The SQL/business implementations and Rust reader are reused, never replaced by a
fixture gateway or a cross-application metadata contract.
"""
from datetime import date,timedelta
from urllib.parse import urlencode
from app.timbangan import logic,service
from app.timbangan.db import hari_ini
from app.timbangan.web import PREFIX
from ..persistence.riwayat import pemeriksaan_pada,pernah_tersimpan
UKURAN_RIWAYAT=(10,20,50,100)
UKURAN_RIWAYAT_BAWAAN=20
ARAH_RETUR=(logic.RETUR_MASUK,logic.RETUR_KELUAR)

async def model_daftar(request,akun,db):
    q = request.query_params
    # "Retur" di filter ini SATU pilihan, bukan dua — RETUR_MASUK (dari
    # pelanggan) dan RETUR_KELUAR (ke supplier) digabung, sebab yang mencari
    # "transaksi retur apa saja hari ini" biasanya tak peduli arahnya dulu.
    # Bawaan TANPA filter: alamat tanpa `arah` menampilkan semua, persis
    # seperti tanpa filter lain mana pun di borang ini.
    arah_pilih = q.get("arah") or ""
    arah_filter = ARAH_RETUR if arah_pilih == "RETUR" else (arah_pilih or None)
    f = service.FilterTransaksi(
        # Transaksi yang dibatalkan tetap tertera di catatan, bertanda
        # "Batal". Truk yang batal bongkar memang pernah datang; menyembunyikan
        # barisnya membuat catatan terlihat rapi dengan cara yang keliru.
        # Ringkasan, ekspor, dan beranda tetap tidak menghitungnya.
        sertakan_void=True,
        arah=arah_filter,
        jenis_kode=q.get("jenis") or None,
        status_kontrol=q.get("status") or None,
        status_tiket=q.get("tiket") or None,
        cari=q.get("cari") or None,
    )
    # Bawaan DUA MINGGU terakhir — diubah dari dua hari atas permintaan
    # pemilik, 4 Oktober 2026.
    #
    # Sempat 30 hari, lalu dipotong ke dua hari dengan alasan performa
    # (halaman tak perlu menghitung & mengirim sebulan penuh untuk kerja
    # sehari-hari). Dua minggu adalah titik tengah: masih jauh lebih ringan
    # dari 30 hari, tapi cukup panjang untuk menoleh ke belakang tanpa harus
    # mengisi tanggal secara manual tiap kali.
    #
    # Rentang yang lebih panjang tidak hilang, hanya tidak lagi jadi bawaan —
    # isian tanggal di atas daftar ada justru untuk itu, dan setiap tautan
    # halaman berikutnya serta tombol ekspor membawa rentang yang sedang
    # dipilih.
    BAWAAN_HARI = 13        # hari ini + 13 hari ke belakang = 14 hari (2 minggu)
    try:
        f.dari = date.fromisoformat(q["dari"]) if q.get("dari") else \
            hari_ini() - timedelta(days=BAWAAN_HARI)
        f.sampai = date.fromisoformat(q["sampai"]) if q.get("sampai") else hari_ini()
    except ValueError:
        f.dari, f.sampai = hari_ini() - timedelta(days=BAWAAN_HARI), hari_ini()

    try:
        halaman = max(1, int(q.get("hal", 1) or 1))
    except ValueError:
        halaman = 1
    ukuran = q.get("per_halaman", "")
    per_halaman = (int(ukuran) if ukuran in {str(n) for n in UKURAN_RIWAYAT}
                   else UKURAN_RIWAYAT_BAWAAN)
    from app.timbangan import riwayat_rust
    data_rust = await riwayat_rust.baca(db, akun, f, halaman, per_halaman)
    if data_rust is not None:
        total, halaman = data_rust.total, data_rust.halaman
        jumlah_halaman = max(1, (total + per_halaman - 1) // per_halaman)
        baris, pemeriksaan = data_rust.baris, data_rust.pemeriksaan
    else:
        total = await service.hitung_transaksi(db, f)
        jumlah_halaman = max(1, (total + per_halaman - 1) // per_halaman)
        halaman = min(halaman, jumlah_halaman)
        # Hitungan nol sudah cukup untuk keadaan kosong. Jangan pindai filter yang
        # sama lagi untuk daftar; GET berikutnya tetap menghitung dari data terbaru.
        baris = (await service.daftar_transaksi(
            db, f, batas=per_halaman, offset=(halaman - 1) * per_halaman)
            if total else [])
        # Hanya membaca keadaan lembar yang nyata. Status kontrol yang tersimpan
        # tidak membuktikan lembar masih dibuka (atau bahwa Produksi memverifikasi).
        pemeriksaan = {}
        if baris:
            pemeriksaan = await pemeriksaan_pada(db,[b.trx.id for b in baris])
    parameter_daftar = {"dari": f.dari.isoformat(), "sampai": f.sampai.isoformat(),
                       "arah": arah_pilih, "jenis": f.jenis_kode, "status": f.status_kontrol,
                       "tiket": f.status_tiket, "cari": f.cari, "per_halaman": per_halaman}

    def alamat(**ganti):
        # Satu pembentuk URL untuk semua halaman. Tidak menyalin query mentah
        # agar pesan kilat dan parameter lain tak menjadi filter tersembunyi.
        nilai = {**parameter_daftar, "hal": halaman, **ganti}
        return PREFIX + "/transaksi?" + urlencode({k: v for k, v in nilai.items() if v})

    def tujuan(path):
        return PREFIX + path + "?" + urlencode({"kembali": alamat()})

    master = data_rust.master if data_rust is not None else await service.daftar_jenis(db, hanya_aktif=False)
    # Keadaan kosong hanya perlu tahu apakah satu tiket pernah tersimpan.
    # Jangan menghitung seluruh arsip untuk membedakannya dari hasil filter kosong.
    belum_ada = data_rust.belum_ada if data_rust is not None else total == 0 and not await pernah_tersimpan(db)
    pencarian_lama = None
    if total == 0 and not belum_ada and (f.cari or '').strip() and date.min < f.dari <= f.sampai:
        # Satu tindakan eksplisit mencari satu jendela sebelumnya, bukan
        # menghapus batas tanggal. Tetap 365 hari dan ukuran halaman terpilih,
        # meskipun petugas mengulangnya untuk arsip yang lebih lama lagi.
        akhir = f.dari - timedelta(days=1)
        awal = date.fromordinal(max(1, f.dari.toordinal() - 365))
        pencarian_lama = dict(dari=awal, sampai=akhir,
            url=alamat(dari=awal.isoformat(), sampai=akhir.isoformat(), hal=1))
    from hashlib import sha256
    import json
    from hmu_identitas.ruang_data import klaim_sesi
    konteks_daftar = sha256(json.dumps(
        {"ruang": klaim_sesi(), "akun": akun.id, "peran": akun.role,
         "filter": parameter_daftar}, sort_keys=True).encode()).hexdigest()
    return dict(
        f=f,
        halaman=halaman,
        per_halaman=per_halaman,
        arah_pilih=arah_pilih,
        total=total,
        baris=baris,
        jumlah_halaman=jumlah_halaman,
        alamat=alamat,
        tujuan=tujuan,
        ukuran_riwayat=UKURAN_RIWAYAT,
        parameter_daftar=parameter_daftar,
        konteks_daftar=konteks_daftar,
        pemeriksaan=pemeriksaan,
        belum_ada=belum_ada,
        pencarian_lama=pencarian_lama,
        jenis=[j for j in master if j.status == "aktif" or j.kode == f.jenis_kode],
        NAMA_JENIS={j.kode: j.nama for j in master},
        kembali=f"{PREFIX}/"
    ), ('laravel-rust' if data_rust is not None else 'native')
