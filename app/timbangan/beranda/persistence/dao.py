"""Existing canonical reads, shared by HTML and React; no new SQL or provider."""
from app.timbangan import service
from app.timbangan.db import hari_ini

async def model(db, akun):
    from app.timbangan import master_baca
    modul = await master_baca.baca(db, akun)
    jumlah = await service.jumlah_antrean(db)
    kelompok = {
        "truk": await service.halaman_antrean(db, "truk", batas=2),
        "partai": await service.halaman_antrean(db, "partai", batas=1),
    }
    terbuka = kelompok["truk"] + kelompok["partai"]
    # ⚠ DIPERSEMPIT KE ORANGNYA SENDIRI SAMPAI 30 September 2026, dan
    # alasannya SUDAH TIDAK BERLAKU. Kalimat lama di sini berbunyi: "rinciannya
    # memang tidak boleh dibuka olehnya, jadi menampilkannya hanya menyodorkan
    # tautan yang berujung akses ditolak". Sekat rincian itu dicabut hari ini
    # atas keputusan pemilik ("sekarang harus bisa lihat semua catatan"), jadi
    # tautannya tak lagi berujung ke mana-mana.
    #
    # Menyisakan penyempitan ini akan membuat beranda berbohong dengan cara
    # yang paling sulit disadari: daftar "hari ini" yang terlihat lengkap
    # padahal separuh pekerjaan pos itu tak tergambar, dan shift yang
    # menggantikan tak punya cara tahu apa yang sudah ditimbang rekannya.
    hari = await service.daftar_transaksi(
        db,
        service.FilterTransaksi(dari=hari_ini(), sampai=hari_ini()),
        batas=8,
    )
    # Komoditas ikut dibawa ke beranda supaya kartunya bisa MEMBENTANG di
    # tempat, bukan mengirim petugas ke halaman pemilihan tersendiri.
    #
    # Satu halaman lebih sedikit berarti satu perjalanan bolak-balik lebih
    # sedikit pada tiap penimbangan — dan di pos timbang, tiap perjalanan itu
    # dibayar dengan berdiri menunggu di samping truk.
    #
    # Dikelompokkan di sini, bukan dengan satu kueri per arah, karena seluruh
    # daftarnya hanya belasan baris: satu kueri lalu dipilah di memori lebih
    # murah daripada enam kueri.
    per_arah: dict[str, list] = {}
    for j in (modul.daftar() if modul is not None else await service.daftar_jenis(db)):
        per_arah.setdefault(j.arah, []).append(j)

    return dict(
        terbuka=terbuka,
        kelompok=kelompok, jumlah_antrean=jumlah,
        hari_lokal=hari_ini(),
        NAMA_JENIS={j.kode: j.nama for j in (modul.daftar(hanya_aktif=False) if modul is not None else await service.daftar_jenis(db, hanya_aktif=False))},
        hari_ini_daftar=hari,
        menganggur=await service.id_menganggur_pada_halaman(db, terbuka),
        per_arah=per_arah,
        # Komoditas yang dibuka untuk JASA — dari kolom `boleh_jasa` di master,
        # bukan dari daftar di kode. Kosong berarti kartunya tak digambar.
        jenis_jasa=(modul.jasa if modul is not None else await service.daftar_jenis_jasa(db)),
        peta=(modul.peta if modul is not None else await service.peta_aturan(db)),
    ), modul
