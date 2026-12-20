import {Button} from 'react-bootstrap';
import {kg} from '../../api/antrean';
import type {LinkedPkTicket} from '../../api/detail';
import {TransferDetail} from './TransferDetail';
export function LinkedPkDetail({ticket:t,zone,panels,onPanel,onRefresh,refreshing}:{ticket:LinkedPkTicket;zone:string;panels:Record<string,boolean>;onPanel:(key:string,open:boolean)=>void;onRefresh:()=>void;refreshing:boolean}){
 const p=t.linked_pk,final=t.status_tiket==='SELESAI'&&t.status_transaksi!=='VOID';
 const status=p.sync_status==='selesai'?'Transfer selesai · stok telah tercatat':p.sync_status==='menunggu_admin'?'Selisih perlu pemeriksaan Admin':final?'Menunggu penyelesaian otomatis':'Menunggu timbang kedua';
 const linked=<section className="rd-transfer-link" aria-label="Perjalanan PK tertaut"><h3>Perjalanan PK #{p.journey_id}</h3><p>Tiket kanonis #{p.ticket_id} · {t.kode}</p>
  <h3>Status sinkronisasi tersimpan</h3><p role="status">{status}</p><p className="bantu">Ini status terakhir tersimpan pada tiket. Membuka halaman tidak mengirim sinkronisasi atau memeriksa stok terkini. Selesai timbang dan penyelesaian perjalanan adalah dua hal terpisah.</p>
  <p>Muatan lot asal tersimpan · PadiFlow: <strong>{p.source_kg===null?'Belum tersedia':kg(p.source_kg)}</strong>. Hasil fisik TeraFlow setelah tara: <strong>{final&&t.berat_barang_kg!==null?kg(t.berat_barang_kg):'Belum selesai'}</strong>.</p>
  {p.items.length?<ul>{p.items.map((item,i)=><li key={i}>{item.lot} · {item.kg===null?'Berat belum tersedia':kg(item.kg)}</li>)}</ul>:<p>Rincian lot asal belum tersedia.</p>}
  <p className="bantu">Selisih kurang dari 0,5% dianggap genap sesuai muatan asal; mulai 0,5% perlu Admin. Selisih hasil timbang tidak dibagi ke lot. Sambungan tertunda diulang otomatis oleh proses yang sudah ada.</p>
  {p.padi_href&&<p><a href={p.padi_href}>Buka perjalanan PadiFlow →</a></p>}<p className="bantu">Akses mengikuti sesi dan izin PadiFlow. Transfer langsung tanpa armada tetap berbeda dari perjalanan timbang tertaut ini.</p>
  <Button variant="primary" onClick={onRefresh} disabled={refreshing}>{refreshing?'Memperbarui…':'Perbarui status baca'}</Button>
 </section>;
 return <div data-detail-linked-pk={t.id}><TransferDetail ticket={t} zone={zone} panels={panels} onPanel={onPanel} linkPanel={linked}/></div>;
}
