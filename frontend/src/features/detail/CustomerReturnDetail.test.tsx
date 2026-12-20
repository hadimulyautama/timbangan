import {afterEach,it,expect,vi} from 'vitest';
import {render,screen,cleanup,within} from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import {CustomerReturnDetail} from './CustomerReturnDetail';
import {readDetail,type CustomerReturnTicket} from '../../api/detail';
const ticket={id:5,kode:'RET-SINTETIS',tanggal:'2026-12-20',arah:'RETUR_MASUK',jenis_kode:'RETUR_PELANGGAN',status_tiket:'SELESAI',status_transaksi:'AKTIF',nomor_polisi:'W 123 UJ',nama_sopir:'Sopir sintetis',timbang1_kg:'15000',timbang2_kg:'14980',berat_bermuatan_kg:'15000',berat_kosong_kg:'14980',netto_timbangan_kg:'20',total_tara_kg:'0',berat_barang_kg:'20',selisih_kg:'0',jumlah_karung:0,status_kontrol:'SESUAI',muatan:[],cetak:[],catatan:null,customer_return:{links:{origin:'https://example.invalid/barang-keluar/9',origin_ticket:'/timbangan/transaksi/10',proposal:'https://example.invalid/retur/pengajuan/7',receipt:'https://example.invalid/retur/8'},device:null,first_actor:'Petugas pertama',second_actor:null,print_actors:[],source:{status:'diterima_otomatis',label:'Diterima otomatis',pesan:null,acuan:'20',data:{tiket_id:5,kode_tiket:'RET-SINTETIS',pelanggan_id:1,pengajuan_id:7,wajib_manual:false,asal:{id:9,kode:'OUT-ASAL',pelanggan_id:1,tiket_id:10,tiket_kode:'OUT-TIKET',kiriman_id:null},muatan:[{outgoing_item_id:11,nama:'Bekatul',merek:null,mutu:null,kemasan:null,satuan:'kg',pemilik:'Pabrik',gudang:'Gudang retur',catatan:null,ukuran_kg:null,berat_kg:'20',tara_toleransi_kg:'0',jumlah_karung:0}],total_rincian_kg:'20',pemeriksaan:{status:'sesuai',alasan:'Sesuai',berat_tiket_kg:'20',berat_rincian_kg:'20',selisih_kg:'0',toleransi_kg:'0'},penerimaan:{id:8,kode:'RET-8',berat_stok_kg:'20',waktu:'2026-12-20T03:00:00Z'}}}}}as unknown as CustomerReturnTicket;
const props={zone:'Asia/Jakarta',panels:{},onPanel:()=>{},onRefresh:()=>{},refreshing:false};
afterEach(()=>{cleanup();vi.unstubAllGlobals();document.querySelectorAll('meta[name="teraflow-customer-return"]').forEach(m=>m.remove());});
it('separates physical result, source origin and receipt; preserves zero bags as bulk',()=>{
 render(<CustomerReturnDetail ticket={ticket}{...props}/>);
 expect(within(screen.getByRole('region',{name:'Hasil timbang retur pelanggan'})).getByText('20,00 kg')).toBeVisible();
 expect(within(screen.getByRole('region',{name:'Catatan penerimaan retur'})).getByText('20,00 kg')).toBeVisible();
 expect(screen.getByText('Curah · tanpa karung')).toBeVisible();expect(screen.getByRole('link',{name:'Buka tiket keluar asal →'})).toHaveAttribute('href','/timbangan/transaksi/10');
 expect(document.querySelector('form')).toBeNull();
});
it.each(['sesuai','menunggu_timbang','calon_manual']as const)('does not turn %s matching into a stock receipt',(status)=>{
 const t=structuredClone(ticket);t.customer_return.source.status=status;t.customer_return.source.label=status;t.customer_return.source.data!.penerimaan=null;delete t.customer_return.links.receipt;
 render(<CustomerReturnDetail ticket={t}{...props}/>);expect(screen.getByRole('status')).toHaveTextContent(status);expect(screen.queryByRole('region',{name:'Catatan penerimaan retur'})).toBeNull();expect(screen.getByText(/Belum ada penerimaan stok/)).toBeVisible();
});
it.each(['dibatasi','tidak_pasti','belum']as const)('keeps physical result without source detail for %s',(status)=>{
 const t=structuredClone(ticket);t.customer_return.source={status,label:status,pesan:'Rincian belum dapat dibaca',acuan:null,data:null};t.customer_return.links={};
 render(<CustomerReturnDetail ticket={t}{...props}/>);expect(within(screen.getByRole('region',{name:'Hasil timbang retur pelanggan'})).getByText('20,00 kg')).toBeVisible();expect(screen.queryByRole('link',{name:/Buka pengiriman asal/})).toBeNull();expect(screen.getAllByText('Belum tersedia').length).toBeGreaterThan(0);
});
it('keeps void measurement historical and never claims a final physical ticket',()=>{
 const t=structuredClone(ticket);t.status_transaksi='VOID';t.void_alasan='Fixture batal';render(<CustomerReturnDetail ticket={t}{...props}/>);
 expect(screen.getByText(/Nilai historis sebelum pembatalan/)).toBeVisible();expect(screen.getByText('Hasil akhir belum tersedia')).toBeVisible();
});
it('refresh is read-only and is disabled during an in-flight read',async()=>{
 const call=vi.fn();const v=render(<CustomerReturnDetail ticket={ticket}{...props}onRefresh={call}/>);await userEvent.click(screen.getByRole('button',{name:'Perbarui status baca'}));expect(call).toHaveBeenCalledOnce();
 v.rerender(<CustomerReturnDetail ticket={ticket}{...props}refreshing/>);expect(screen.getByRole('button',{name:'Memperbarui…'})).toBeDisabled();
});
function mark(){const m=document.createElement('meta');m.name='teraflow-customer-return';m.content='5';document.head.append(m);history.replaceState({},'','/timbangan/transaksi/5');}
function body(){return {contract:1,scope:'scope-1',state:'detail',ticket,native_href:'/timbangan/transaksi/5?mode=native',back_href:'/timbangan/transaksi',actions:[]};}
function reply(data:unknown,status=200){return new Response(JSON.stringify(data),{status,headers:{'content-type':'application/json'}});}
it('uses one scoped no-store reader',async()=>{
 mark();const fetch=vi.fn().mockResolvedValue(reply(body()));vi.stubGlobal('fetch',fetch);
 const r=await readDetail('5','/timbangan/transaksi',new AbortController().signal,'scope-1');expect(r.contract).toBe(3);expect(fetch).toHaveBeenCalledOnce();expect(fetch.mock.calls[0][0]).toMatch(/^\/timbangan\/api\/v1\/detail-retur-pelanggan\?/);expect(fetch.mock.calls[0][1].cache).toBe('no-store');
});
it.each(['scope','id','status'])('rejects changed %s rather than showing data',async(kind)=>{
 mark();const d=structuredClone(body());if(kind==='scope')d.scope='other';if(kind==='id')d.ticket.id=8;if(kind==='status')d.ticket.customer_return.source.status='invented'as never;
 vi.stubGlobal('fetch',vi.fn().mockResolvedValue(reply(d)));await expect(readDetail('5','',new AbortController().signal,'scope-1')).rejects.toMatchObject({status:kind==='scope'?409:503});
});
it('keeps old backend missing route Native and missing ticket404',async()=>{
 mark();const fetch=vi.fn().mockResolvedValueOnce(reply({detail:'Not Found'},404)).mockResolvedValueOnce(reply({code:'NOT_FOUND'},404));vi.stubGlobal('fetch',fetch);
 const r=await readDetail('5','https://invalid.example',new AbortController().signal,'scope-1');expect(r.state).toBe('native');expect(r.back_href).toBe('/timbangan/transaksi');await expect(readDetail('5','',new AbortController().signal,'scope-1')).rejects.toMatchObject({status:404});
});

it('preserves four decimals for bag tolerance and explicit positive discrepancy',()=>{
 const t=structuredClone(ticket);t.customer_return.source.data!.muatan[0].jumlah_karung=1;t.customer_return.source.data!.muatan[0].tara_toleransi_kg='0.3333';t.customer_return.source.data!.pemeriksaan!.selisih_kg='0.5';
 render(<CustomerReturnDetail ticket={t}{...props}/>);expect(screen.getByText('0,3333 kg')).toBeVisible();expect(screen.getByText('+0,50 kg')).toBeVisible();
});
