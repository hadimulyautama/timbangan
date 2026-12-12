KATEGORI = (
    ("akun", "Akun saya", "Profil, sandi, dan informasi akun", '<circle cx="12" cy="8" r="4"/><path d="M4 22v-3a8 8 0 0 1 16 0v3"/>'),
    ("printer", "Pos & printer", "Alamat printer, pemeriksaan, dan uji cetak", '<path d="M6 8V3h12v5M6 17H3V8h18v9h-3M6 14h12v8H6z"/>'),
    ("aturan", "Aturan timbang & tara umum", "Aturan komoditas, tara umum, dan master kemasan", '<path d="M12 3v18M7 21h10M3 7h18M5 7l-4 8h8zM19 7l-4 8h8z"/>'),
    ("pihak", "Pihak & integrasi", "Pemantauan pihak dan pembaruan kontak Kledo", '<rect x="3" y="3" width="18" height="18" rx="3"/><circle cx="12" cy="9" r="3"/><path d="M7 19a5 5 0 0 1 10 0"/>'),
    ("pengguna", "Pengguna & akses", "Pengguna, peran, kode perangkat, dan jejak audit", '<circle cx="9" cy="8" r="3"/><path d="M2 21v-3a7 7 0 0 1 14 0v3M17 5a3 3 0 0 1 0 6M18 14a5 5 0 0 1 4 5v2"/>'),
    ("sistem", "Sistem & operasional", "Batas alat, identitas bukti, keamanan, dan versi", '<path d="M4 6h16M4 12h16M4 18h16"/><circle cx="8" cy="6" r="2"/><circle cx="16" cy="12" r="2"/><circle cx="10" cy="18" r="2"/>'),
)

def kategori_untuk(*, admin: bool, kelola: bool) -> list[dict]:
    """Catalogue only; destination routes retain all guards."""
    return [dict(kode=k, nama=n, ket=d, ikon=i) for k, n, d, i in KATEGORI
            if (k != "pihak" or admin) and (k != "pengguna" or kelola)]
