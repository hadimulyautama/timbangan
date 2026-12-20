import {Button} from 'react-bootstrap';
import {kg} from '../../api/antrean';
import type {LinkedTicket} from '../../api/detail';
const Weight=({v}:{v:string|null})=><strong className="weight">{v===null?'Belum tersedia':kg(v)}</strong>;
export function LinkedShippingDetail({ticket:t,onRefresh,refreshing}:{ticket:LinkedTicket,onRefresh:()=>void,refreshing:boolean}){
 const c=t.shipping_cycle;const ack={missing:'Belum ada konfirmasi untuk revisi tiket ini',preparing:'Persiapan konfirmasi tertunda',pending:'Konfirmasi acuan tertunda',confirmed:'Konfirmasi acuan tersimpan diterima'}[c.ack];
 return <div data-detail-shipping-cycle={t.id}>
  <section className="detail-card"><h2>{t.kode} · Selesai timbang</h2><p>Pengiriman · Keluar · {t.nomor_polisi||'Plat belum tercatat'} · {t.nama_sopir||'Sopir belum tercatat'}</p>
   <div className="detail-metrics"><div><span>Hasil fisik TeraFlow setelah tara</span><Weight v={t.berat_barang_kg}/></div><div><span>Acuan normatif tersimpan · PadiFlow</span><Weight v={c.normative_kg}/></div></div>
   <p>Acuan berasal dari barang yang tercatat dimuat. Ini snapshot tersimpan, bukan pembacaan timbangan terpisah per pelanggan dan bukan jaminan muatan terbaru.</p>
  </section>
  <section className="detail-card" aria-label="Identitas dan sinkronisasi siklus"><h2>Tiket dan siklus</h2><dl className="detail-rows"><div><dt>Tiket kanonis</dt><dd>#{t.id} · {t.kode}</dd></div><div><dt>UUID siklus fisik</dt><dd className="text-break">{c.id}</dd></div><div><dt>Revisi fisik tersimpan</dt><dd>{c.physical_revision}</dd></div>{c.source_version!==null&&<div><dt>Versi acuan tersimpan</dt><dd>{c.source_version}</dd></div>}</dl>
   <h3>Binding tiket PadiFlow</h3><p>{c.binding_label}</p><h3>Sinkronisasi acuan · langkah terpisah</h3><p role="status">{ack}</p><p>Konfirmasi mengikuti acuan dan revisi tiket yang tersimpan. Perubahan muatan berikutnya perlu diperiksa melalui rincian lama. Selesai timbang dan konfirmasi acuan tidak menyatakan stok atau seluruh pengiriman sudah selesai.</p>
   <Button variant="primary" onClick={onRefresh} disabled={refreshing}>{refreshing?'Memperbarui…':'Perbarui status baca'}</Button><p className="text-body-secondary">Tombol ini hanya membaca ulang. Tidak menautkan tiket, mengirim konfirmasi, mengubah acuan atau memindahkan stok.</p>
  </section>
  <section className="detail-card"><h2>Muatan normatif per pelanggan</h2>{c.groups.map((g,i)=><details className="detail-cargo" key={g.customer_id??i} open={i===0}><summary><strong>{g.customer}</strong> · <Weight v={g.subtotal}/></summary><p>Acuan pelanggan; hasil fisik tetap satu hasil seluruh truk.</p>{g.items.map((r,n)=><article className="detail-cargo" key={n}><h3>{r.name}</h3><p>{r.quantity} {r.unit} · <Weight v={r.kg}/></p>{r.order&&<p>Perintah {r.order}</p>}</article>)}</details>)}</section>
  <section className="detail-card"><h2>Rekaman fisik tersimpan</h2><dl className="detail-rows">{[['Timbang pertama · kosong',t.timbang1_kg],['Timbang kedua · bermuatan',t.timbang2_kg],['Netto timbangan',t.netto_timbangan_kg],['Total tara',t.total_tara_kg],['Berat barang',t.berat_barang_kg],['Acuan dokumen tiket',t.berat_acuan_kg],['Selisih tersimpan',t.selisih_kg]].map(([label,v])=><div key={label}><dt>{label}</dt><dd><Weight v={v}/></dd></div>)}</dl><p>Angka fisik dan tara dibaca dari tiket yang sama; tidak dihitung ulang dari muatan PadiFlow.</p></section>
  <section className="detail-card"><h2>Jejak dan tindakan</h2><p>Perangkat {c.device||'belum tercatat'} · revisi {t.jumlah_revisi}</p><p>{t.catatan||'Tidak ada catatan.'}</p><p>Riwayat cetak, koreksi acuan dan percobaan verifikasi tetap melalui rincian lengkap sesuai izin existing.</p></section>
 </div>;
}
