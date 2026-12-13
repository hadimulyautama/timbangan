import {afterEach,beforeEach,expect,it,vi} from 'vitest';
import {render,screen,cleanup,fireEvent,waitFor} from '@testing-library/react';
import {QueryClient,QueryClientProvider} from '@tanstack/react-query';
import {HomePage} from './HomePage';
import {readHome,type Home} from '../../api/beranda';
vi.mock('../antrean/legacyWork',()=>({requiresNative:vi.fn().mockResolvedValue(false)}));
const option=(href:string,label='Komoditas sintetis')=>({href:'/timbangan/'+href,label,rule:'Tara kanonis'});
const ticket={id:1,href:'/timbangan/tiket/1',title:'UJI 123 AB',party:'Pihak sintetis',tags:[{label:'Tahap 2',tone:'netral' as const}],lines:['Gabah kering · Barang masuk','Timbang pertama · sejak 13/12 08:00'],code:'UJI-1',emphasis:'',action:'Timbang kedua'};
const home:Home={contract:1,scope:'fixture-a',akun:'1',nama:'Operator Sintetis',peran:'Petugas Timbang',zona:'Asia/Jakarta',versi:'142',perangkat:'UJI',hari:'13 Desember 2026',navigasi:[{href:'/timbangan/',label:'Beranda'},{href:'/timbangan/tiket',label:'Tiket Aktif'},{href:'/timbangan/transaksi',label:'Riwayat'},{href:'/timbangan/pengaturan',label:'Pengaturan'}],cards:[{key:'masuk',label:'Barang masuk',description:'Penerimaan barang · pilih komoditas',options:[option('timbang/GABAH_KERING'),option('timbang/DINAMIS_UJI','Komoditas baru')]},{key:'jasa',label:'Barang masuk jasa',description:'Titipan jasa giling · barang pelanggan',options:[option('jasa/GABAH_KERING')]},{key:'partai',label:'Barang masuk — partai kecil',description:'Ditimbang satu per satu, tetap satu kode',options:[option('partai/GABAH_KERING/baru')]},{key:'pengiriman',label:'Pengiriman',description:'Muatan mengikuti Produksi · bisa beberapa komoditas dan kemasan',options:[option('timbang/PENGIRIMAN')]},{key:'transfer',label:'Transfer internal',description:'Pindah barang antar unit sendiri',options:[option('timbang/TRANSFER')]},{key:'retur',label:'Retur',description:'Dari pelanggan, atau ke supplier',options:[option('timbang/RETUR_PELANGGAN'),option('timbang/RETUR_SUPPLIER')]},{key:'bebas',label:'Jasa timbang',description:'Menimbang barang pihak lain',options:[option('timbang/BEBAS')]}],counts:{truk:1,partai:0},waiting:{truk:[ticket],partai:[]},recent:[]};
const response=(body:unknown,status=200)=>new Response(JSON.stringify(body),{status,headers:{'Content-Type':'application/json'}});
let qc:QueryClient;
function start(){qc=new QueryClient({defaultOptions:{queries:{retry:false,gcTime:0}}});return render(<QueryClientProvider client={qc}><HomePage/></QueryClientProvider>);}
beforeEach(()=>{localStorage.clear();Object.defineProperty(document,'visibilityState',{configurable:true,value:'visible'});vi.stubGlobal('fetch',vi.fn().mockImplementation((url:string)=>Promise.resolve(response(url.endsWith('/konteks')?home:url.endsWith('/keadaan')?{n:'a'}:home))));});
afterEach(()=>{cleanup();qc?.clear();vi.unstubAllGlobals();});
it('shows all seven server cards, dynamic commodity options and unchanged Native action links in one canonical shell',async()=>{
 start();await screen.findByRole('heading',{name:'Mulai penimbangan'});
 const cards=document.querySelector('.tf-actions-grid')!;expect(cards.children).toHaveLength(7);
 for(const d of cards.querySelectorAll('details'))fireEvent.click(d.querySelector('summary')!);
 for(const card of home.cards)for(const o of card.options)expect(cards.querySelector('a[href="'+o.href+'"]')).not.toBeNull();
 expect(screen.getByRole('link',{name:/Timbang kedua →/})).toHaveAttribute('href','/timbangan/tiket/1');
 expect(document.querySelector('#menu-timbang a[href="/timbangan/laporan"]')).toBeNull();
 expect(document.querySelectorAll('#menu-timbang')).toHaveLength(1);expect(document.querySelector('.pd-desktop-back')).toBeNull();expect(document.body).toHaveClass('tf-pos');
 expect(document.querySelectorAll('form')).toHaveLength(0);expect(document.querySelectorAll('details[name]')).toHaveLength(0);
 expect(fetch).toHaveBeenCalledWith('/timbangan/api/v1/beranda',expect.objectContaining({credentials:'same-origin',cache:'no-store'}));
});
it('uses the server empty/role model without inventing cards or losing fallback',async()=>{
 const limited={...home,cards:[home.cards[3]],counts:{truk:0,partai:0},waiting:{truk:[],partai:[]}};
 vi.mocked(fetch).mockImplementation((url)=>Promise.resolve(response(String(url).endsWith('/keadaan')?{n:'a'}:limited)));
 start();await screen.findByText('Semua penimbangan sudah tuntas.');expect(document.querySelector('.tf-actions-grid')!.children).toHaveLength(1);expect(screen.getByText('Belum ada penimbangan hari ini.')).toBeVisible();
});
it('shows retry/native fallback on read failure and hides cards on revoked session',async()=>{
 vi.mocked(fetch).mockResolvedValue(response({},503));const v=start();await screen.findByRole('button',{name:'Coba lagi'});expect(screen.getByRole('link',{name:'Buka Beranda lama'})).toHaveAttribute('href','/timbangan/?mode=native');
 vi.mocked(fetch).mockResolvedValue(response({},403));fireEvent.click(screen.getByRole('button',{name:'Coba lagi'}));await screen.findByRole('link',{name:'Periksa sesi'});expect(document.querySelector('.tf-actions-grid')).toBeNull();v.unmount();
});
it('a late response cannot restore the previous company after hiding and restoring the page',async()=>{
 let finish:((r:Response)=>void)|undefined;
 vi.mocked(fetch).mockImplementationOnce(()=>new Promise(r=>{finish=r;}));start();await waitFor(()=>expect(finish).toBeDefined());
 Object.defineProperty(document,'visibilityState',{configurable:true,value:'hidden'});fireEvent(document,new Event('visibilitychange'));
 const next={...home,scope:'fixture-b',akun:'2',nama:'Perusahaan B sintetis',cards:[home.cards[3]]};vi.mocked(fetch).mockImplementation((url)=>Promise.resolve(response(String(url).endsWith('/keadaan')?{n:'b'}:next)));
 Object.defineProperty(document,'visibilityState',{configurable:true,value:'visible'});fireEvent(document,new Event('visibilitychange'));await screen.findByText('Perusahaan B sintetis · perangkat UJI');finish!(response(home));
 await waitFor(()=>expect(document.querySelector('.tf-actions-grid')!.children).toHaveLength(1));expect(screen.queryByText('Operator Sintetis · perangkat UJI')).toBeNull();
});
it('rejects cross-scope and malformed/external response links before rendering',async()=>{
 vi.mocked(fetch).mockResolvedValue(response(home));await expect(readHome(new AbortController().signal,'different-scope')).rejects.toMatchObject({status:409});
 const bad={...home,cards:[{...home.cards[0],options:[{...home.cards[0].options[0],href:'https://invalid.example/'}]}]};vi.mocked(fetch).mockResolvedValue(response(bad));await expect(readHome(new AbortController().signal)).rejects.toMatchObject({status:503});
});
