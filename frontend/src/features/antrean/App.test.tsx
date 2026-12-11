import {afterEach,beforeEach,describe,expect,it,vi} from 'vitest';
import {render,screen,waitFor,cleanup,fireEvent} from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import {MemoryRouter} from 'react-router-dom';
import {QueryClient,QueryClientProvider} from '@tanstack/react-query';
import {App} from './App';
import type {Page} from '../../api/antrean';
vi.mock('./legacyWork',()=>({requiresNative:()=>Promise.resolve(false)}));
let client:QueryClient;let calls:string[];let size=20;let total=45;let mobile=false;
const ctx={contract:1,versi:'135',akun:'1',scope:'actor-a',nama:'Operator Sintetis',peran:'Petugas Timbang',zona:'Asia/Jakarta',navigasi:[{href:'/timbangan/',label:'Beranda'},{href:'/timbangan/tiket',label:'Tiket Aktif'},{href:'/timbangan/transaksi',label:'Riwayat'},{href:'/timbangan/pengaturan',label:'Pengaturan'}]};
const page=(url:URL):Page=>{const s=Number(url.searchParams.get('batas')||20),n=Number(url.searchParams.get('halaman')||1),q=url.searchParams.get('q')||'';const t=q==='missing'?0:total;
return {contract:1,scope:'actor-a',filter:{q,batas:s as 20},total:t,truk:2,partai:total,halaman:n,ukuran:s as 20,baris:Array.from({length:Math.min(s,Math.max(0,t-(n-1)*s))},(_,i)=>({id:(n-1)*s+i+1,kode:'UJI-'+((n-1)*s+i+1),pihak:'Pihak Sintetis',jenis_kode:'TEST',jenis:'Jenis dinamis',arah:'MASUK',jasa:false,kegiatan:'Barang masuk',berat_kg:'50.125',waktu:'2026-12-08T10:00:00+07:00',langkah:2}))};};
let intercept:(url:URL)=>Promise<Response>|undefined;
const response=(data:unknown,status=200)=>new Response(JSON.stringify(data),{status,headers:{'content-type':'application/json'}});
function start(path='/tiket?tab=partai'){
 client=new QueryClient({defaultOptions:{queries:{retry:false,gcTime:0}}});
 return render(<QueryClientProvider client={client}><MemoryRouter useTransitions={false} initialEntries={[path]}><App/></MemoryRouter></QueryClientProvider>);
}
beforeEach(()=>{mobile=false;calls=[];size=20;total=45;intercept=()=>undefined;
 Object.defineProperty(document,'visibilityState',{configurable:true,value:'visible'});
 vi.mocked(window.matchMedia).mockImplementation((q:string)=>({matches:mobile,media:q,addEventListener:vi.fn(),removeEventListener:vi.fn(),addListener:vi.fn(),removeListener:vi.fn()} as unknown as MediaQueryList));
 vi.stubGlobal('fetch',vi.fn(async(raw:string)=>{const u=new URL(raw,'http://uji');calls.push(u.pathname+u.search);const handled=intercept(u);if(handled)return handled;if(u.pathname.endsWith('/konteks'))return response(ctx);if(u.pathname.endsWith('/keadaan'))return response({n:'marker-1'});return response(page(u));}));
});
afterEach(()=>{cleanup();client?.clear();vi.clearAllMocks();});
describe('real React queue entry',()=>{
 it('requests only a bounded page and resets the page on size/filter changes',async()=>{
  start();await screen.findByRole('heading',{name:'UJI-1'});expect(screen.getAllByRole('heading',{name:/UJI-/})).toHaveLength(20);
  await userEvent.click(screen.getByRole('button',{name:'Berikutnya'}));await screen.findByRole('heading',{name:'UJI-21'});expect(calls.some(c=>c.includes('halaman=2'))).toBe(true);
  await userEvent.selectOptions(screen.getByLabelText('Ditampilkan'),'10');await screen.findByRole('heading',{name:'UJI-1'});expect(screen.getAllByRole('heading',{name:/UJI-/})).toHaveLength(10);
  await userEvent.type(screen.getByLabelText('Cari kode atau pihak'),'missing');await userEvent.click(screen.getByRole('button',{name:'Cari'}));await screen.findByText('Tidak ada tiket yang cocok');expect(calls.at(-1)).toContain('batas=10');expect(calls.at(-1)).toContain('halaman=1');
 });
 it('removes obsolete clickable cards while the next page is pending',async()=>{
  let finish:(r:Response)=>void=()=>{};
  intercept=u=>u.searchParams.get('halaman')==='2'?new Promise(r=>{finish=r;}):undefined;
  start();await screen.findByRole('heading',{name:'UJI-1'});
  await userEvent.click(screen.getByRole('button',{name:'Berikutnya'}));
  await screen.findByText('Memuat partai kecil…');
  expect(screen.queryByRole('heading',{name:'UJI-1'})).toBeNull();
  finish(response(page(new URL('http://uji/?halaman=2'))));
  await screen.findByRole('heading',{name:'UJI-21'});
  expect(document.querySelector('[data-ticket-results]')).toHaveAttribute('data-page','2');
 });
 it('keeps the shell visible while data waits and retries failures, not fake zero',async()=>{
  let fail=true;intercept=u=>u.pathname.endsWith('/partai')&&fail?Promise.resolve(response({message:'Jaringan fixture terputus'},503)):undefined;
  start();await screen.findByText('Jaringan fixture terputus');expect(screen.getByRole('heading',{name:'Tiket Aktif'})).toBeVisible();expect(screen.queryByText('Tidak ada partai yang terbuka')).toBeNull();
  fail=false;await userEvent.click(screen.getByRole('button',{name:'Coba lagi'}));await screen.findByRole('heading',{name:'UJI-1'});
 });
 it('does not let an older search response overwrite the new filter',async()=>{
  let finish:(r:Response)=>void=()=>{};
  intercept=u=>u.searchParams.get('q')==='slow'?new Promise(r=>{finish=r;}):undefined;
  start();await screen.findByRole('heading',{name:'UJI-1'});
  await userEvent.type(screen.getByLabelText('Cari kode atau pihak'),'slow');await userEvent.click(screen.getByRole('button',{name:'Cari'}));
  await userEvent.clear(screen.getByLabelText('Cari kode atau pihak'));await userEvent.type(screen.getByLabelText('Cari kode atau pihak'),'missing');await userEvent.click(screen.getByRole('button',{name:'Cari'}));
  await screen.findByText('Tidak ada tiket yang cocok');finish(response(page(new URL('http://uji/?q=slow'))));
  await waitFor(()=>expect(screen.queryByRole('heading',{name:'UJI-1'})).toBeNull());
 });
 it('discards cached operational rows after a fresh identity refusal',async()=>{
  start();await screen.findByRole('heading',{name:'UJI-1'});
  intercept=u=>u.pathname.endsWith('/konteks')?Promise.resolve(response({message:'Sesi fixture berakhir'},401)):undefined;
  Object.defineProperty(document,'visibilityState',{configurable:true,value:'hidden'});fireEvent(document,new Event('visibilitychange'));expect(screen.queryByRole('heading',{name:'UJI-1'})).toBeNull();
  Object.defineProperty(document,'visibilityState',{configurable:true,value:'visible'});fireEvent(document,new Event('visibilitychange'));
  await screen.findByText('Sesi fixture berakhir');expect(screen.queryByRole('heading',{name:'UJI-1'})).toBeNull();
 });
 it('retries only the failed mobile batch and stops appending when totals change',async()=>{
  mobile=true;let observe:((e:{isIntersecting:boolean}[])=>void)|undefined;
  vi.stubGlobal('IntersectionObserver',class {constructor(cb:typeof observe){observe=cb;}observe(){}disconnect(){}unobserve(){}});
  let fail=true;intercept=u=>u.searchParams.get('halaman')==='2'&&fail?Promise.resolve(response({message:'Batch kedua terputus'},503)):undefined;
  start();await screen.findByRole('heading',{name:'UJI-1'});await waitFor(()=>expect(observe).toBeDefined());
  fireEvent.scroll(window);observe!([{isIntersecting:true}]);
  await screen.findByText('Batch kedua terputus');expect(screen.getAllByRole('heading',{name:/UJI-/})).toHaveLength(20);
  fail=false;await userEvent.click(screen.getByRole('button',{name:'Coba lagi'}));await screen.findByRole('heading',{name:'UJI-40'});
  expect(screen.getAllByRole('heading',{name:/UJI-/})).toHaveLength(40);
  total=44;observe!([{isIntersecting:true}]);await screen.findByRole('heading',{name:'UJI-44'});
  await screen.findByText('Ada pembaruan tiket.');const before=calls.filter(c=>c.includes('/partai')).length;observe!([{isIntersecting:true}]);
  await waitFor(()=>expect(calls.filter(c=>c.includes('/partai')).length).toBe(before));
 });

});

it('keeps an unfiltered zero-Partai state distinct from search-empty and failure',async()=>{
 total=0;start();await screen.findByRole('heading',{name:'Tidak ada partai yang terbuka'});
 expect(screen.getByText('0 dari 0 partai kecil')).toBeVisible();
 expect(screen.getByLabelText('Cari kode atau pihak')).toHaveValue('');
 expect(screen.getByRole('link',{name:'Partai kecil (0)'})).toHaveAttribute('aria-current','page');
 expect(screen.queryByText('Tidak ada tiket yang cocok')).toBeNull();
 expect(screen.queryByRole('button',{name:'Coba lagi'})).toBeNull();
 expect(screen.getByRole('button',{name:'Berikutnya'})).toBeDisabled();
});
