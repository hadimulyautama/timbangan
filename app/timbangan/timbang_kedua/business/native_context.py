from uuid import uuid4
from datetime import timedelta
from app.timbangan import service,logic,pengiriman,klien_produksi
from app.timbangan.db import sekarang
from app.timbangan.web import PREFIX
from app.timbangan.tautan_produksi import retur_supplier_curah

async def build(request,akun,db,baris):
    transaksi_id = baris.trx.id
    aturan = service.aturan_dari_snapshot(baris.trx) or await service.aturan_untuk(db, baris.trx.jenis_kode)
    # Nilai tersimpan, termasuk nol dan empat desimal, menang atas saran.
    # Tiket lama tidak membaca sampling/master hari ini untuk mengganti tara.
    tara, _ = await service.tara_disarankan(db, supplier_id=None, aturan=aturan)
    asal_id = None
    if baris.trx.muatan:
        tara = float(baris.trx.muatan[0].tara_per_karung_kg)
        asal_id = baris.trx.muatan[0].tara_standar_id
    integrasi_muatan = None
    integrasi_error = None
    from app.timbangan import siklus_pengiriman as cycle
    cycle_binding=await cycle.binding(db,transaksi_id)
    cycle_binding_status=await cycle.binding_status(db,akun,baris.trx)if cycle_binding else None
    from app.timbangan import kemasan_tara, mode_mandiri
    mandiri = await mode_mandiri.pengiriman(db, baris.trx)
    if baris.trx.arah == logic.KELUAR and not mandiri:
        try:
            from app.timbangan import klien_produksi
            if cycle_binding:
                who=await cycle.actor(db,akun,shared=True);await db.commit()
                integrasi_muatan=cycle.source(cycle.envelope(await cycle.read_source(cycle_binding.siklus_id,who)),cycle_binding)
            else:integrasi_muatan = await pengiriman.baca(db, transaksi_id)
        except (klien_produksi.ProduksiTakTersedia, pengiriman.MuatanTidakSah, service.LayananError) as e:
            integrasi_error = str(e)
    jam_form = sekarang()
    # Perangkat/API dapat mencatat detik. Nilai menit akan tampak SEBELUM
    # timbang pertama pada menit yang sama. HTML menerima milidetik; bulatkan
    # ke atas kurang dari 1 ms agar pemotongan presisi juga tidak memundurkan.
    jam_form += timedelta(microseconds=(-jam_form.microsecond) % 1000)
    # Saat masuk dari Detail Timbang Bebas, pertahankan filter asal baca.
    # Hanya tujuan navigasi GET; formulir dan penulis tetap memakai jalur lama.
    from app.timbangan.operator.business.navigation import kembali_truk
    asal_truk = kembali_truk(request.query_params.get("kembali", ""))
    asal_detail_baca = None
    if not asal_truk and baris.trx.arah == logic.BEBAS and request.query_params.get('kembali'):
        from app.timbangan.detail.business.services import kembali as kembali_baca
        asal_detail_baca = kembali_baca(request.query_params['kembali'])
    key = str(uuid4())
    native_receipt_proof = None
    if db.bind.dialect.name == 'postgresql':
        from app.timbangan.barang_masuk.write.native_plain import _snapshot, form_proof
        native_receipt_proof = form_proof(await _snapshot(db, transaksi_id), akun, key, transaksi_id)
    from app.timbangan.retur_masuk import curah
    curah_proof=await curah.read(db,baris.trx.kode,akun)
    return dict( native_receipt_proof=native_receipt_proof, muatan_curah=service.samping_curah(aturan),
        kunci=key, b=baris, aturan=aturan, sekarang=jam_form,
        tara=tara, asal_tara_id=asal_id,
        retur_curah=bool(curah_proof) or await retur_supplier_curah(db, baris.trx),retur_curah_proof=curah_proof,
        integrasi_muatan=integrasi_muatan, integrasi_error=integrasi_error,cycle_binding=cycle_binding,cycle_binding_status=cycle_binding_status,
        pk_mandiri=bool(baris.trx.pengiriman_pk_id) and await mode_mandiri.aktif(db),
        mandiri=mandiri, tara_kemasan=(await kemasan_tara.daftar(db) or []) if mandiri else [],
        boleh_koreksi=service.boleh_mengubah(baris.trx, akun)[0],
        kembali=asal_truk or asal_detail_baca or f"{PREFIX}/tiket",
        asal_detail_baca=asal_detail_baca,
    )
