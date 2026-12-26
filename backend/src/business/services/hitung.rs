//! Rumus timbang. Tanpa database dan tanpa kerangka web.
//!
//!     Netto Timbangan = berat bermuatan - berat kosong
//!     Total Tara      = jumlah(karung x tara per karung) + tara lain
//!     Berat Barang    = Netto Timbangan - Total Tara
//!     Selisih         = Berat Barang - Berat Acuan
//!
//! Selama `app/timbangan/logic.py` masih dipakai, keduanya harus menghasilkan
//! angka dan kalimat yang sama; dijaga `tests/pg/test_hitung_rust.py`. Karena
//! itu urutan pemeriksaan dan penjumlahannya tidak boleh diubah sendiri-sendiri.
use crate::business::models::hitung::{Aturan, Hasil, Timbangan};

const TIDAK_ADA: &str = "TIDAK_ADA";

/// Pembulatan setengah-genap atas nilai biner yang sebenarnya, seperti `round` Python.
fn bulat(nilai: f64, digit: usize) -> f64 {
    format!("{nilai:.digit$}").parse().unwrap_or(nilai)
}

/// 1234.56 menjadi "1.234,6".
fn angka(nilai: f64) -> String {
    let teks = format!("{nilai:.1}");
    let (tanda, sisa) = teks.strip_prefix('-').map_or(("", teks.as_str()), |s| ("-", s));
    let (utuh, pecahan) = sisa.split_once('.').unwrap_or((sisa, "0"));
    let mut hasil = String::from(tanda);
    for (i, c) in utuh.chars().enumerate() {
        if i > 0 && (utuh.len() - i).is_multiple_of(3) {
            hasil.push('.');
        }
        hasil.push(c);
    }
    hasil + "," + pecahan
}

/// Kegagalannya kalimat yang langsung dibaca petugas.
pub fn hitung(t: &Timbangan) -> Result<Hasil, String> {
    // NaN lolos dari setiap perbandingan, jadi ditolak sebelum yang lain.
    for (nama, nilai) in [
        ("berat bermuatan", Some(t.berat_bermuatan_kg)),
        ("berat kosong", t.berat_kosong_kg),
        ("tara lain", Some(t.tara_lain_kg)),
    ] {
        if nilai.is_some_and(|n| !n.is_finite()) {
            return Err(format!("{nama} bukan angka yang bisa dipakai."));
        }
    }
    let muatan = t.muatan.iter().flat_map(|b| {
        [("Tara per karung", b.tara_per_karung_kg), ("Berat acuan", b.berat_acuan_kg)]
    });
    for (nama, nilai) in std::iter::once(("Tara lain", t.tara_lain_kg)).chain(muatan) {
        if !nilai.is_finite() || nilai < 0.0 {
            return Err(format!("{nama} harus berupa angka yang tidak negatif."));
        }
    }
    let bermuatan = t.berat_bermuatan_kg;
    if bermuatan <= 0.0 {
        return Err("Berat timbang harus lebih dari 0 kg.".into());
    }
    if bermuatan > t.kapasitas_kg {
        return Err(format!(
            "Melebihi kapasitas jembatan timbang ({:.0} kg) — angka ini tidak mungkin.",
            t.kapasitas_kg
        ));
    }
    if let Some(kosong) = t.berat_kosong_kg {
        if kosong <= 0.0 {
            return Err("Berat truk kosong harus lebih dari 0 kg.".into());
        }
        if kosong >= bermuatan {
            return Err("Berat truk kosong harus lebih kecil daripada berat bermuatan.".into());
        }
    }

    let kosong = t.berat_kosong_kg.unwrap_or(0.0);
    let netto = bermuatan - kosong;
    let karung: i64 = t.muatan.iter().map(|b| b.jumlah_karung).sum();
    // Keputusan pemilik: retur dicatat langsung dari selisih jembatan, tanpa
    // potongan kemasan.
    let total_tara = if matches!(t.aturan.arah.as_str(), "RETUR_MASUK" | "RETUR_KELUAR") {
        0.0
    } else {
        let kemasan = t.muatan.iter().fold(0.0, |jumlah, b| {
            jumlah + bulat(b.jumlah_karung as f64 * b.tara_per_karung_kg, 4)
        });
        kemasan + t.tara_lain_kg
    };
    let barang = netto - total_tara;
    if barang < 0.0 {
        return Err("Tara lebih besar daripada netto timbangan.".into());
    }

    // Acuan nol berarti dokumennya belum ada, bukan dokumen yang menyebut nol
    // kilo; tanpa pembedaan ini seluruh muatan terhitung sebagai selisih.
    let acuan = t.muatan.iter().fold(0.0, |jumlah, b| jumlah + b.berat_acuan_kg);
    let ada_acuan = t.aturan.acuan != TIDAK_ADA && acuan > 0.0;
    let selisih = if ada_acuan { barang - acuan } else { 0.0 };
    let persen = if ada_acuan { selisih / acuan * 100.0 } else { 0.0 };
    let (bawah, atas, status, keterangan) = nilai(&t.aturan, selisih, acuan, karung, ada_acuan);

    Ok(Hasil {
        berat_bermuatan_kg: bulat(bermuatan, 3),
        berat_kosong_kg: bulat(kosong, 3),
        netto_timbangan_kg: bulat(netto, 3),
        jumlah_karung: karung,
        total_tara_kg: bulat(total_tara, 3),
        berat_barang_kg: bulat(barang, 3),
        berat_acuan_kg: bulat(acuan, 3),
        selisih_kg: bulat(selisih, 3),
        selisih_persen: bulat(persen, 4),
        batas_bawah_kg: bawah.map(|n| bulat(n, 2)),
        batas_atas_kg: atas.map(|n| bulat(n, 2)),
        status,
        keterangan,
    })
}

/// Lebar batas dalam kg menurut jenis ambang komoditasnya.
fn lebar(jenis: &str, nilai: f64, acuan: f64, karung: i64) -> Option<f64> {
    match jenis {
        "PER_TON" => Some(acuan / 1000.0 * nilai),
        "PER_KARUNG" => Some(karung as f64 * nilai),
        "TETAP" => Some(nilai),
        _ => None,
    }
}

type Penilaian = (Option<f64>, Option<f64>, &'static str, String);

fn nilai(a: &Aturan, selisih: f64, acuan: f64, karung: i64, ada_acuan: bool) -> Penilaian {
    if a.ambang_jenis == TIDAK_ADA || a.acuan == TIDAK_ADA {
        let kalimat = "Tidak ada dokumen pembanding — yang dicatat beratnya saja.";
        return (None, None, "TANPA_KONTROL", kalimat.into());
    }
    if !ada_acuan {
        let dokumen = if a.acuan == "NOTA" { "Nota" } else { "Surat jalan" };
        return (None, None, "TANPA_KONTROL", format!(
            "{dokumen} belum diisi, jadi tidak ada pembanding. Selisih baru \
             dihitung setelah beratnya dilengkapi lewat Koreksi."
        ));
    }
    let batas = lebar(&a.ambang_jenis, a.ambang_nilai, acuan, karung).unwrap_or(0.0);
    let kurang = if -selisih > 0.0 { -selisih } else { 0.0 };

    match a.ambang_arah.as_str() {
        "TIDAK_BOLEH_KURANG" => {
            let (status, kalimat) = if selisih < 0.0 {
                ("KURANG", format!(
                    "Kurang {} kg dari surat jalan — tambah muatan, atau tutup paksa dengan alasan.",
                    angka(kurang)
                ))
            } else if selisih > batas {
                ("KELEBIHAN", format!(
                    "Lebih {} kg, di atas batas {} kg.", angka(selisih), angka(batas)
                ))
            } else {
                ("NORMAL", "Dalam batas kelebihan yang wajar.".into())
            };
            (Some(0.0), Some(batas), status, kalimat)
        }
        "KURANG_SAJA" => {
            let (status, kalimat) = if kurang > batas {
                ("PERLU_PEMERIKSAAN", format!(
                    "Kekurangan {} kg melewati batas {} kg.", angka(kurang), angka(batas)
                ))
            } else {
                let wajar = "Kekurangan masih dalam batas kewajaran; kelebihan diperbolehkan.";
                ("NORMAL", wajar.into())
            };
            (Some(-batas), None, status, kalimat)
        }
        // Kurang dan lebih sama-sama diperiksa.
        _ => {
            let jarak = selisih.abs();
            let investigasi = a.ambang_investigasi_nilai
                .map(|n| lebar(&a.ambang_jenis, n, acuan, karung).unwrap_or(n));
            let (status, kalimat) = match investigasi {
                Some(i) if jarak > i => ("INVESTIGASI", format!(
                    "Selisih {} kg melewati batas investigasi {} kg.", angka(jarak), angka(i)
                )),
                _ if jarak > batas => ("PERLU_PEMERIKSAAN", format!(
                    "Selisih {} kg melewati batas {} kg.", angka(jarak), angka(batas)
                )),
                _ => ("NORMAL", "Masih dalam batas kewajaran.".into()),
            };
            (Some(-batas), Some(batas), status, kalimat)
        }
    }
}

#[cfg(test)]
mod tests {
    use super::{angka, bulat};

    #[test]
    fn pembulatan_dan_penulisan_mengikuti_python() {
        assert_eq!([bulat(0.125, 2), bulat(0.375, 2), bulat(2.675, 2)], [0.12, 0.38, 2.67]);
        assert_eq!([angka(1234567.25), angka(-999.96), angka(0.05)], ["1.234.567,2", "-1.000,0", "0,1"]);
    }
}
