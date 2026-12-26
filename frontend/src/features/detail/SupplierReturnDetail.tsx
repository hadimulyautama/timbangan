import type {ReactNode} from 'react';
import {Button} from 'react-bootstrap';
import {kg} from '../../api/antrean';
import type {SupplierReturnTicket} from '../../api/detail';
function Weight({value}:{value:string|null|undefined}){return <strong>{value==null?'Belum tersedia':kg(value)}</strong>;}
function time(value:string|null|undefined,zone:string){return value?new Intl.DateTimeFormat('id-ID',{timeZone:zone,dateStyle:'medium',timeStyle:'short'}).format(new Date(value)):'Belum tercatat';}
export function SupplierReturnDetail({ticket:t,zone,panels,onPanel,onRefresh,refreshing}:{ticket:SupplierReturnTicket;zone:string;panels:Record<string,boolean>;onPanel:(key:string,open:boolean)=>void;onRefresh:()=>void;refreshing:boolean}){
 const r=t.supplier_return,s=r.source,p=s.pengajuan,saved=t.status_tiket==='SELESAI',final=saved&&t.status_transaksi!=='VOID';
 const line=(label:string,value:ReactNode)=><div key={label}><dt>{label}</dt><dd>{value??'Belum tercatat'}</dd></div>;
 const sourceBase=r.source_href?.replace(/\/retur-supplier\/\d+$/,'');
 return <div data-detail-supplier-return={t.id}>
  <section className="detail-card" aria-label="Hasil timbang retur pemasok"><h2>{t.kode}</h2><p>{t.pihak} · Retur ke pemasok</p><p>{t.status_transaksi==='VOID'?'Dibatalkan':final?'Selesai timbang':t.status_tiket==='TERBUKA'?'Menunggu timbang kedua':'Ditutup tanpa timbang kedua'}</p>
   <h3>Berat retur menurut timbangan TeraFlow</h3><p>{final?<Weight value={t.berat_barang_kg}/>:<strong>Hasil akhir belum tersedia</strong>}</p>
   {t.status_transaksi==='VOID'&&<p role="status">Nilai historis sebelum pembatalan · bukan bukti timbang yang sah. {t.void_alasan}</p>}{t.tutup_paksa_alasan&&<p>{t.tutup_paksa_alasan}</p>}
   <p>Selesai timbang tidak menyatakan barang sudah keluar, stok berkurang, atau pemasok sudah menerima.</p>
  </section>
  <section className="detail-card" aria-label="Pengajuan Retur ke Supplier PadiFlow" data-supplier-return-status={s.status}>
   <h2>Pengajuan Retur ke Supplier · PadiFlow</h2><strong role="status">{s.label}</strong>{s.pesan&&<p>{s.pesan}</p>}
   <p>Status pengajuan dan pencatatan PadiFlow terpisah dari hasil timbang fisik serta kontrol TeraFlow.</p>
   {p?<><dl className="detail-rows">{([['Pengajuan',p.kode],['Supplier',p.supplier],['Penerimaan asal',p.penerimaan],['Nota penerimaan',p.nota],['Alasan pengajuan',p.alasan],['Catatan pengajuan',p.catatan]]as[string,string|null][]).map(([l,v])=>line(l,v))}</dl>
    {p.penyelesaian&&<section aria-label="Pengeluaran awal PadiFlow"><h3>Catatan pengeluaran awal · historis</h3><dl className="detail-rows">{line('Kode pengeluaran',p.penyelesaian.kode)}{line('Waktu pengeluaran',time(p.penyelesaian.waktu,zone))}{line('Bobot pengeluaran awal',<Weight value={p.penyelesaian.total_kg}/>)}{line('Metode verifikasi PadiFlow',p.penyelesaian.metode_verifikasi)}</dl><p>Penyelesaian gudang bukan konfirmasi penerimaan pemasok.</p></section>}
    {p.efektif?<section aria-label="Pencatatan efektif PadiFlow"><h3>Pencatatan efektif terbaru · PadiFlow</h3><dl className="detail-rows">{line('Revisi pencatatan PadiFlow',p.efektif.versi)}{line('Bobot pencatatan efektif',<Weight value={p.efektif.total_kg}/>)}{line('Pembatalan administratif',p.efektif.dibatalkan_administratif?'Tercatat':'Tidak tercatat')}{line('Keberadaan dalam catatan PadiFlow',p.efektif.keberadaan==='di_luar'?'Dinyatakan masih di luar':p.efektif.keberadaan==='kembali'?'Dinyatakan kembali':'Belum dinyatakan')}</dl><p>Angka ini merupakan pencatatan PadiFlow setelah koreksi, bukan bacaan timbangan baru. Pengajuan dan pengeluaran awal tetap sebagai riwayat. Pembatalan atau pernyataan kembali bukan bukti penerimaan pemasok maupun penerimaan kembali ke gudang.</p></section>:p.efektif_dibatasi?<p role="status">Pembaca pencatatan efektif sedang dinonaktifkan. Angka pengajuan dan pengeluaran awal tetap historis; periksa PadiFlow.</p>:null}
    <h3>Barang dalam pengajuan</h3>{p.items.map(item=><article className="detail-cargo" key={item.kunci_sumber}><h4>{item.nama} · {item.kode}</h4><dl className="detail-rows">{line('Identitas sumber',item.kunci_sumber)}{line('Gudang',item.gudang)}{line('Pemilik',item.pemilik)}{line('Jumlah pengajuan',item.jumlah+' '+item.satuan)}{line('Bobot pengajuan',<Weight value={item.bobot_kg}/>)}</dl></article>)}
    <p>Total bobot pengajuan: <Weight value={p.total_kg}/></p><p>Rincian PadiFlow bukan hasil timbang terpisah atau pembanding baru.</p>
    {r.source_href&&<p><a href={r.source_href}>Buka pengajuan dan audit di PadiFlow →</a></p>}{p.penerimaan_tiket_id===null?<p>Penerimaan asal dicatat di PadiFlow tanpa tiket timbang.</p>:sourceBase&&<p><a href={sourceBase+'/barang-masuk/'+p.penerimaan_tiket_id}>Buka penerimaan asal di PadiFlow →</a></p>}
   </>:s.status==='belum_terhubung'?<p>Belum ada relasi pengajuan untuk tiket ini. Kode, catatan atau nama tidak dianggap sebagai tautan.</p>:null}
   <p>Membuka atau menyegarkan halaman hanya membaca. Tidak memverifikasi, mengirim callback, atau memindahkan stok. Tautan mengikuti sesi dan izin PadiFlow.</p>
   <Button onClick={onRefresh} disabled={refreshing}>{refreshing?'Memperbarui…':'Perbarui status baca'}</Button>
  </section>
  <details className="detail-card" open={panels.perhitungan??false} onToggle={e=>onPanel('perhitungan',e.currentTarget.open)}><summary>Perhitungan tersimpan</summary><h2>Perhitungan tersimpan</h2><dl className="detail-rows">
   {line('Pertama · kosong sebelum muat',<Weight value={t.timbang1_kg}/>)}{line('Waktu pertama',time(t.timbang1_waktu,zone))}{line('Kedua · bermuatan sesudah muat',<Weight value={t.timbang2_kg}/>)}{line('Waktu kedua',time(t.timbang2_waktu,zone))}
   {saved&&([['Berat bermuatan',t.berat_bermuatan_kg],['Berat kosong',t.berat_kosong_kg],['Netto jembatan timbang',t.netto_timbangan_kg],['Tara tersimpan',t.total_tara_kg],['Berat barang',t.berat_barang_kg],['Acuan dokumen tiket',t.berat_acuan_kg],['Selisih tersimpan',t.selisih_kg]]as[string,string|null][]).map(([l,v])=>line(l,<Weight value={v}/>))}{line('Kontrol TeraFlow',t.status_kontrol||'Belum tersedia')}
  </dl><p>Hasil dan tara tersimpan tidak dihitung ulang dari master atau pencatatan PadiFlow. Nilai kosong tidak dianggap nol.</p></details>
  <details className="detail-card" open={panels.jejak??false} onToggle={e=>onPanel('jejak',e.currentTarget.open)}><summary>Jejak &amp; dokumen</summary><h2>Identitas perjalanan</h2><dl className="detail-rows">{line('Tiket',t.kode)}{line('Tanggal',t.tanggal)}{line('Nomor polisi',t.nomor_polisi||'Belum tercatat')}{line('Sopir',t.nama_sopir||'Belum tercatat')}{line('Perangkat',r.device)}{line('Jumlah karung',t.jumlah_karung)}{line('Revisi tiket',t.jumlah_revisi)}{line('Petugas pertama',r.first_actor)}{line('Petugas kedua',r.second_actor)}</dl>
   <h3>Catatan</h3><p className="preserve-lines">{t.catatan||'Tidak ada catatan.'}</p>
   <h3>Muatan tiket tersimpan</h3>{t.muatan.map((m,i)=><article className="detail-cargo" key={i}><b>{m.jenis_kode}</b><p>{m.nomor_acuan||'Tanpa nomor dokumen'} · {m.jumlah_karung} karung</p><p>Acuan <Weight value={m.berat_acuan_kg}/> · tara per karung <Weight value={m.tara_per_karung_kg}/></p>{m.catatan&&<p>{m.catatan}</p>}</article>)}
   <h3>Riwayat cetak</h3>{t.cetak.length?t.cetak.map((c,i)=><article className="detail-cargo" key={i}><b>Cetak {c.urutan} · {c.format} · revisi {c.revisi}</b><p>{time(c.waktu,zone)} · {r.print_actors[i]?.name||'Petugas belum tercatat'}</p><p>{c.alasan||'Cetak pertama'}</p></article>):<p>Belum ada catatan cetak.</p>}<p>Pratinjau dokumen tidak menyatakan printer berhasil mencetak. Koreksi dan cetak tetap melalui rincian lengkap sesuai izin.</p>
  </details>
 </div>;
}
