import {afterEach,beforeEach,it,expect,vi} from 'vitest';
import {render,screen,cleanup,fireEvent} from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import {MemoryRouter,Routes,Route} from 'react-router-dom';
import {QueryClient,QueryClientProvider} from '@tanstack/react-query';
import {DetailApp} from './DetailApp';
vi.mock('../antrean/legacyWork',()=>({requiresNative:()=>Promise.resolve(false)}));
let client:QueryClient;let fail=false;let expired=false;let finish:((r:Response)=>void)|undefined;let slow=false;
const context={contract:1,scope:'actor-a',akun:'1',versi:'135',nama:'Operator Sintetis',peran:'Petugas Timbang',zona:'Asia/Jakarta',navigasi:[]};
const ticket={id:5,kode:'UJI-PARTAI',pihak:'Pihak sintetis',jenis:'Jenis dinamis',jenis_kode:'BEBAS',cara_timbang:'PARTAI',status_tiket:'TERBUKA',status_transaksi:'AKTIF',timbang1_kg:'0.010',timbang2_kg:null,berat_barang_kg:null,jumlah_revisi:2,jumlah_karung:0,langkah:[{urutan:1,berat_kg:'0.010',waktu:'2026-12-08T03:00:00+00:00',catatan:'<script>fixture</script>'}],muatan:[],cetak:[],pemeriksaan:null,catatan:'Baris satu\nBaris dua',timbang1_waktu:'2026-12-08T03:00:00+00:00'};
const payload={contract:3,scope:'actor-a',state:'detail',ticket,back_href:'/timbangan/tiket?tab=partai&halaman=2&batas=50&posisi=5',native_href:'/timbangan/transaksi/5?mode=native',actions:[{label:'Lanjutkan partai',href:'/timbangan/partai/5'},{label:'Koreksi',href:'/timbangan/transaksi/5/koreksi'}]};
const response=(j:unknown,status=200)=>new Response(JSON.stringify(j),{status,headers:{'Content-Type':'application/json'}});
function start(){client=new QueryClient({defaultOptions:{queries:{retry:false,gcTime:0}}});render(<QueryClientProvider client={client}><MemoryRouter initialEntries={['/transaksi/5?kembali=%2Ftimbangan%2Ftiket%3Ftab%3Dpartai']}><Routes><Route path="/transaksi/:id" element={<DetailApp/>}/></Routes></MemoryRouter></QueryClientProvider>);}
beforeEach(()=>{fail=false;expired=false;slow=false;finish=undefined;Object.defineProperty(document,'visibilityState',{configurable:true,value:'visible'});vi.stubGlobal('fetch',vi.fn(async(raw:string)=>{
 const u=new URL(raw,'http://uji');
 if(u.pathname.endsWith('/konteks'))return expired?response({message:'Sesi berakhir'},401):response(context);
 if(fail)return response({message:'Jaringan fixture terputus'},503);
 if(slow)return new Promise<Response>(resolve=>{finish=resolve;});
 return response(payload);
}));});
afterEach(()=>{cleanup();client?.clear();vi.clearAllMocks();});
it('keeps shell while pending, then shows exact kg, steps, escaped notes and old action URLs',async()=>{
 slow=true;start();expect(screen.getByRole('heading',{name:'Detail Tiket'})).toBeVisible();await screen.findByText('Memuat rincian tiket…');
 while(!finish)await new Promise(r=>setTimeout(r,10));finish(response(payload));
 await screen.findByRole('heading',{name:'UJI-PARTAI'});
 expect(screen.getAllByText('0,01 kg')).toHaveLength(2);expect(screen.getByText('<script>fixture</script>')).toBeVisible();
 expect(document.querySelector('main script')).toBeNull();expect(screen.getByRole('link',{name:'Koreksi'})).toHaveAttribute('href','/timbangan/transaksi/5/koreksi');
 expect(screen.getByRole('link',{name:'Kembali'})).toHaveAttribute('href',payload.back_href);
 expect(document.querySelector('form')).toBeNull();expect(screen.queryByText('Jumlah karung')).toBeNull();
});
it('retries a failed read without invented empty or zero values',async()=>{
 fail=true;start();await screen.findByText('Jaringan fixture terputus');expect(screen.queryByText('0,00 kg')).toBeNull();
 fail=false;await userEvent.click(screen.getByRole('button',{name:'Coba lagi'}));await screen.findByRole('heading',{name:'UJI-PARTAI'});
});
it('removes operational data before rechecking a restored expired session',async()=>{
 start();await screen.findByRole('heading',{name:'UJI-PARTAI'});expired=true;
 Object.defineProperty(document,'visibilityState',{configurable:true,value:'hidden'});fireEvent(document,new Event('visibilitychange'));
 expect(screen.queryByRole('heading',{name:'UJI-PARTAI'})).toBeNull();
 Object.defineProperty(document,'visibilityState',{configurable:true,value:'visible'});fireEvent(document,new Event('visibilitychange'));
 await screen.findByText('Sesi berakhir');expect(screen.queryByRole('heading',{name:'UJI-PARTAI'})).toBeNull();
});

it('labels the stored total deduction including other tare without recomputing it',async()=>{
 const finished={...payload,ticket:{...ticket,status_tiket:'SELESAI',berat_bermuatan_kg:'50.000',netto_timbangan_kg:'50.000',tara_lain_kg:'1.500',total_tara_kg:'3.500',berat_barang_kg:'46.500',jumlah_karung:2,muatan:[{jenis_kode:'BEBAS',jumlah_karung:2,tara_per_karung_kg:'1.0000',berat_acuan_kg:'50.000',nomor_acuan:'NOTA-UJI',catatan:null}]}};
 vi.stubGlobal('fetch',vi.fn(async(raw:string)=>response(new URL(raw,'http://uji').pathname.endsWith('/konteks')?context:finished)));
 start();await screen.findByText('Perhitungan tersimpan');
 expect(screen.getByText('Total pengurang (termasuk tara lain)').closest('div')).toHaveTextContent('3,50 kg');
 expect(screen.getByText('Tara lain').closest('div')).toHaveTextContent('1,50 kg');
 expect(screen.getByText('Tara per karung:').closest('p')).toHaveTextContent('1,00 kg');
 expect(screen.queryByText('Tara karung')).toBeNull();
});

it('shows stored truck readings, not a guessed temporary net weight',async()=>{
 const truck={...payload,ticket:{...ticket,cara_timbang:'DUA_KALI',timbang1_kg:'15000.125',langkah:[]},actions:[{label:'Lanjutkan timbang kedua',href:'/timbangan/tiket/5'}]};
 vi.stubGlobal('fetch',vi.fn(async(raw:string)=>response(new URL(raw,'http://uji').pathname.endsWith('/konteks')?context:truck)));
 start();await screen.findByText('Dua kali timbang',{exact:false});
 expect(screen.getAllByText('15.000,13 kg')).toHaveLength(2);expect(screen.getByText('1 kali')).toBeVisible();
 expect(screen.queryByText('Berat sementara')).toBeNull();expect(screen.getByRole('link',{name:'Lanjutkan timbang kedua'})).toHaveAttribute('href','/timbangan/tiket/5');
});
it('shows both exact truck readings after completion while keeping stored result',async()=>{
 const truck={...payload,ticket:{...ticket,cara_timbang:'DUA_KALI',status_tiket:'SELESAI',timbang1_kg:'15000.125',timbang2_kg:'5000.010',timbang2_waktu:'2026-12-08T04:00:00+00:00',berat_barang_kg:'9999.865',total_tara_kg:'0.250',langkah:[]}};
 vi.stubGlobal('fetch',vi.fn(async(raw:string)=>response(new URL(raw,'http://uji').pathname.endsWith('/konteks')?context:truck)));
 start();await screen.findAllByText('2 kali');expect(screen.getByText('5.000,01 kg')).toBeVisible();expect(screen.getAllByText('9.999,87 kg')).toHaveLength(2);
});

it('reads completed inspection without a closing form, business recalculation or internal steps',async()=>{
 const exam={id:7,status:'SELESAI',kategori_hasil:'PERLU_TINDAK_LANJUT',kategori_label:'Perlu tindak lanjut manajemen',catatan_resolusi:'Temuan <script>contoh</script>\nBaris kedua',ditutup_pada:'2026-12-09T04:00:00+00:00',dilaporkan_ke:'Penanggung jawab sintetis'};
 vi.stubGlobal('fetch',vi.fn(async(raw:string)=>new URL(raw,'http://uji').pathname.endsWith('/konteks')?response(context):response({...payload,ticket:{...ticket,status_tiket:'SELESAI',cara_timbang:'DUA_KALI',timbang1_kg:'15000.125',timbang2_kg:'5000.010',berat_barang_kg:'9999.865',pemeriksaan:exam},actions:[]})));
 start();expect(await screen.findByRole('heading',{name:'Pemeriksaan selesai'})).toBeVisible();
 expect(screen.getByText('Perlu tindak lanjut manajemen')).toBeVisible();expect(screen.getByText(/Temuan <script>contoh/)).toBeVisible();
 expect(screen.getByRole('link',{name:'Lihat lembar pemeriksaan lama'})).toHaveAttribute('href','/timbangan/transaksi/5?mode=native#pemeriksaan');
 expect(document.querySelector('main script')).toBeNull();expect(screen.queryByRole('button',{name:'Tutup pemeriksaan'})).not.toBeInTheDocument();expect(document.querySelector('form')).toBeNull();
 expect(screen.getAllByText('9.999,87 kg').length).toBeGreaterThan(0);
});

it('uses the canonical permitted shell and Native appearance preferences for operational detail',async()=>{
 localStorage.setItem('pd.tema.timbang','dark');localStorage.setItem('hmu.sidebar.lebar.timbangan','300');
 const permitted={...context,navigasi:[{href:'/timbangan/',label:'Beranda'},{href:'/timbangan/tiket',label:'Tiket Aktif'},{href:'/timbangan/transaksi',label:'Riwayat Timbang'}]};
 vi.stubGlobal('fetch',vi.fn(async(raw:string)=>response(new URL(raw,'http://uji').pathname.endsWith('/konteks')?permitted:payload)));
 start();await screen.findByRole('heading',{name:'UJI-PARTAI'});
 expect(document.querySelectorAll('#menu-timbang')).toHaveLength(1);
 expect(document.querySelector('.desktop-nav,.topbar,.bottom-nav')).toBeNull();
 expect(document.querySelector('#menu-timbang a[aria-current="page"]')).toHaveAttribute('href','/timbangan/tiket');
 expect(document.querySelector('#menu-timbang a[href="/timbangan/laporan"]')).toBeNull();
 expect(document.body).toHaveClass('padiflow-ui','pd-timbang');expect(document.body).not.toHaveClass('terik');
 expect(screen.getByRole('separator',{name:'Ubah lebar sidebar'})).toHaveAttribute('aria-valuenow','300');
 await userEvent.click(screen.getByRole('button',{name:'Buka menu'}));
 fireEvent.keyDown(document.getElementById('menu-timbang')!,{key:'Escape'});
 expect(screen.getByRole('button',{name:'Buka menu'})).toHaveFocus();
 expect(screen.getByRole('link',{name:'Kembali'})).toHaveAttribute('href',payload.back_href);
 expect(document.querySelector('form')).toBeNull();
});


it('shows inbound receipt status without rendering legacy QC enrichment',async()=>{
 const inbound={...payload,ticket:{...ticket,arah:'MASUK',cara_timbang:'DUA_KALI',langkah:[]},incoming:{status:'tercatat',label:'Catatan penerimaan tersedia',pesan:null,qc:[{status:'QC-RAHASIA',putaran:[{hasil:'QC-NILAI'}]}]}};
 vi.stubGlobal('fetch',vi.fn(async(raw:string)=>response(new URL(raw,'http://uji').pathname.endsWith('/konteks')?context:inbound)));
 start();await screen.findByRole('heading',{name:'Penerimaan PadiFlow'});
 expect(screen.getByText('Catatan penerimaan tersedia')).toBeVisible();
 expect(screen.getByRole('link',{name:'Lihat rincian penerimaan lengkap'})).toBeVisible();
 expect(document.body).not.toHaveTextContent(/QC-RAHASIA|QC-NILAI|Penerimaan & QC|Mutu penerimaan/);
});
