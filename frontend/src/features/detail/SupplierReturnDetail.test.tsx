import {afterEach,it,expect,vi} from 'vitest';
import {render,screen,cleanup,within} from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import {SupplierReturnDetail} from './SupplierReturnDetail';
import {readDetail,type SupplierReturnTicket} from '../../api/detail';
const ticket={id:5,kode:'RS-SINTETIS',tanggal:'2026-12-20',arah:'RETUR_KELUAR',jenis_kode:'RETUR_SUPPLIER',status_tiket:'SELESAI',status_transaksi:'AKTIF',nomor_polisi:'W 123 UJ',nama_sopir:'Sopir sintetis',timbang1_kg:'5000',timbang2_kg:'5050',berat_bermuatan_kg:'5050',berat_kosong_kg:'5000',netto_timbangan_kg:'50',total_tara_kg:'0',tara_lain_kg:'0',berat_barang_kg:'50',berat_acuan_kg:null,selisih_kg:null,jumlah_karung:0,status_kontrol:'TANPA_KONTROL',muatan:[],cetak:[],catatan:null,supplier_return:{source_href:'https://example.invalid/retur-supplier/7',device:null,first_actor:'Petugas pertama',second_actor:null,print_actors:[],source:{status:'selesai_gudang',label:'Selesai di gudang · PadiFlow',pesan:null,pengajuan:{id:7,kode:'RS-7',supplier:'Pemasok sintetis',penerimaan:'MASUK-1',penerimaan_tiket_id:9,nota:null,alasan:'Fixture',catatan:null,total_kg:'50',items:[{kunci_sumber:'bp:9',kode:'B9',nama:'Bekatul',gudang:'G1',pemilik:'Pabrik',satuan:'kg',jumlah:'50',bobot_kg:'50'}],penyelesaian:{kode:'RSK-7',waktu:'2026-12-20T03:00:00Z',total_kg:'50',metode_verifikasi:'otomatis'},efektif:{versi:2,total_kg:'20',dibatalkan_administratif:false,keberadaan:null}}}}}as unknown as SupplierReturnTicket;
const props={zone:'Asia/Jakarta',panels:{},onPanel:()=>{},onRefresh:()=>{},refreshing:false};
afterEach(()=>{cleanup();vi.unstubAllGlobals();document.querySelectorAll('meta[name="teraflow-supplier-return"]').forEach(m=>m.remove());});
it('separates physical50 initial50 and effective20 without claiming a receipt',()=>{
 render(<SupplierReturnDetail ticket={ticket} {...props}/>);
 expect(within(screen.getByRole('region',{name:'Hasil timbang retur pemasok'})).getByText('50,00 kg')).toBeVisible();
 expect(within(screen.getByRole('region',{name:'Pengeluaran awal PadiFlow'})).getByText('50,00 kg')).toBeVisible();
 expect(within(screen.getByRole('region',{name:'Pencatatan efektif PadiFlow'})).getByText('20,00 kg')).toBeVisible();
 expect(screen.getByText(/bukan bacaan timbangan baru/)).toBeVisible();expect(document.querySelector('form')).toBeNull();
 expect(screen.getByRole('link',{name:'Buka penerimaan asal di PadiFlow →'})).toHaveAttribute('href','https://example.invalid/barang-masuk/9');
});
it('penerimaan asal tanpa tiket timbang tidak diberi tautan kosong',()=>{
 const t=structuredClone(ticket);t.supplier_return.source.pengajuan!.penerimaan_tiket_id=null;render(<SupplierReturnDetail ticket={t} {...props}/>);
 expect(screen.getByText('Penerimaan asal dicatat di PadiFlow tanpa tiket timbang.')).toBeVisible();expect(screen.queryByRole('link',{name:/Buka penerimaan asal/})).toBeNull();
});
it.each(['dibatasi','tidak_pasti','belum_terhubung']as const)('keeps local result when source is %s',(status)=>{
 const t=structuredClone(ticket);t.supplier_return.source={status,label:status,pesan:'Sumber belum dapat dipastikan',pengajuan:null};t.supplier_return.source_href=null;
 render(<SupplierReturnDetail ticket={t}{...props}/>);expect(screen.getByRole('status')).toHaveTextContent(status);expect(within(screen.getByRole('region',{name:'Hasil timbang retur pemasok'})).getByText('50,00 kg')).toBeVisible();expect(screen.queryByRole('region',{name:'Pencatatan efektif PadiFlow'})).toBeNull();expect(screen.queryByRole('link',{name:/Buka pengajuan/})).toBeNull();
});
it('shows historical void, open and null values without a successful result',()=>{
 const t=structuredClone(ticket);t.status_transaksi='VOID';t.void_alasan='Pembatalan sintetis';render(<SupplierReturnDetail ticket={t}{...props}/>);
 expect(screen.getByText(/Nilai historis sebelum pembatalan/)).toBeVisible();expect(screen.getByText('Hasil akhir belum tersedia')).toBeVisible();
});
it('refresh invokes only read callback and disables during refresh',async()=>{
 const call=vi.fn();const view=render(<SupplierReturnDetail ticket={ticket}{...props}onRefresh={call}/>);
 await userEvent.click(screen.getByRole('button',{name:'Perbarui status baca'}));expect(call).toHaveBeenCalledOnce();
 view.rerender(<SupplierReturnDetail ticket={ticket}{...props}onRefresh={call}refreshing/>);expect(screen.getByRole('button',{name:'Memperbarui…'})).toBeDisabled();
});
function mark(){const m=document.createElement('meta');m.name='teraflow-supplier-return';m.content='5';document.head.append(m);history.replaceState({},'','/timbangan/transaksi/5');}
function body(){return {contract:1,scope:'scope-1',state:'detail',ticket,native_href:'/timbangan/transaksi/5?mode=native',back_href:'/timbangan/transaksi',actions:[]};}
function reply(data:unknown,status=200){return new Response(JSON.stringify(data),{status,headers:{'content-type':'application/json'}});}
it('dispatches one narrow no-store API and validates scope',async()=>{
 mark();const fetch=vi.fn().mockResolvedValue(reply(body()));vi.stubGlobal('fetch',fetch);const result=await readDetail('5','/timbangan/transaksi',new AbortController().signal,'scope-1');expect(result.contract).toBe(3);expect(fetch).toHaveBeenCalledOnce();expect(fetch.mock.calls[0][0]).toMatch(/^\/timbangan\/api\/v1\/detail-retur-supplier\?/);expect(fetch.mock.calls[0][1].cache).toBe('no-store');
});
it.each(['scope','id','status'])('rejects changed %s without using ticket data',async(kind)=>{
 mark();const d=structuredClone(body());if(kind==='scope')d.scope='other';if(kind==='id')d.ticket.id=8;if(kind==='status')d.ticket.supplier_return.source.status='invented'as never;
 vi.stubGlobal('fetch',vi.fn().mockResolvedValue(reply(d)));await expect(readDetail('5','',new AbortController().signal,'scope-1')).rejects.toMatchObject({status:kind==='scope'?409:503});
});
it('new client with old missing route returns Native, while missing ticket remains404',async()=>{
 mark();const fetch=vi.fn().mockResolvedValueOnce(reply({detail:'Not Found'},404)).mockResolvedValueOnce(reply({code:'NOT_FOUND'},404));vi.stubGlobal('fetch',fetch);
 const r=await readDetail('5','/timbangan/transaksi',new AbortController().signal,'scope-1');expect(r.state).toBe('native');expect(r.native_href).toContain('mode=native');await expect(readDetail('5','',new AbortController().signal,'scope-1')).rejects.toMatchObject({status:404});
});

it.each(['diajukan','dibatalkan']as const)('keeps %s proposal separate from physical finalization',(status)=>{
 const t=structuredClone(ticket),p=t.supplier_return.source.pengajuan!;t.supplier_return.source.status=status;t.supplier_return.source.label=status;delete p.penyelesaian;delete p.efektif;
 render(<SupplierReturnDetail ticket={t}{...props}/>);expect(screen.getByRole('status')).toHaveTextContent(status);expect(screen.getByText('Bekatul · B9')).toBeVisible();expect(screen.queryByRole('region',{name:'Pengeluaran awal PadiFlow'})).toBeNull();
});
