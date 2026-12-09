import {afterEach,beforeEach,expect,it,vi} from 'vitest';
import {render,screen,cleanup,waitFor,fireEvent,act} from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import {QueryClient,QueryClientProvider} from '@tanstack/react-query';
import {BrowserRouter} from 'react-router-dom';
import {RekapApp} from './RekapApp';
vi.mock('../antrean/legacyWork',()=>({requiresNative:async()=>false}));

const scope='company-41-session';
const context={contract:1,scope,akun:'102',nama:'Admin sintetis',peran:'Admin',zona:'Asia/Jakarta',versi:'139',navigasi:[{href:'/timbangan/laporan',label:'Laporan'},{href:'/timbangan/pengaturan',label:'Pengaturan'}],defaults:{dari:'2026-11-09',sampai:'2026-12-09'}};
const summary={jumlah:51,tiket_terbuka:6,perlu_periksa:21,pemeriksaan_terbuka:3,jumlah_pemeriksaan_terbuka:7,masuk_kg:'1250.125',keluar_kg:'800.000',total_barang_kg:'2050.125',total_selisih_kg:'-15.250'};
const rows=Array.from({length:21},(_,i)=>({id:100-i,kode:'UJI-'+(100-i),pihak:'Pihak sintetis '+(100-i),tanggal:'2026-12-09',nomor_polisi:'UJI',jenis:'Gabah Basah',status_kontrol:'INVESTIGASI',status_label:'INVESTIGASI',selisih_kg:'-1.125',pemeriksaan:i%2?'SELESAI':'DIBUKA'}));
let calls:string[],deny:boolean,fail:boolean,mobile:boolean,intersect:IntersectionObserverCallback,contextOverride:(()=>Promise<Response>)|undefined;
class Source{static current:Source;onmessage:((e:{data:string})=>void)|null=null;onerror:(()=>void)|null=null;constructor(){Source.current=this;}close(){}}
const response=(data:unknown,status=200)=>({ok:status===200,status,headers:new Headers({'content-type':'application/json'}),json:async()=>data,text:async()=>JSON.stringify(data)}) as Response;
beforeEach(()=>{
 calls=[];deny=false;fail=false;mobile=false;contextOverride=undefined;
 history.replaceState({},'','/timbangan/laporan');
 Object.defineProperty(document,'visibilityState',{configurable:true,value:'visible'});
 vi.stubGlobal('matchMedia',()=>({get matches(){return mobile;},addEventListener:vi.fn(),removeEventListener:vi.fn(),addListener:vi.fn(),removeListener:vi.fn()}));
 vi.stubGlobal('IntersectionObserver',class{constructor(cb:IntersectionObserverCallback){intersect=cb;}observe(){}disconnect(){}});
 vi.stubGlobal('EventSource',Source);
 vi.stubGlobal('fetch',vi.fn(async(input:string)=>{
  const u=new URL(input,location.origin);calls.push(u.pathname+u.search);
  if(u.pathname.endsWith('/konteks'))return contextOverride?contextOverride():response(context);
  if(u.pathname.endsWith('/keadaan'))return response({n:'marker1'});
  const filter={dari:u.searchParams.get('dari')||context.defaults.dari,sampai:u.searchParams.get('sampai')||context.defaults.sampai};
  if(u.pathname.endsWith('/selisih')){
   if(deny)return response({code:'ACCESS_DENIED',message:'Akses dicabut.'},403);
   const page=Number(u.searchParams.get('halaman')||1),size=Number(u.searchParams.get('batas')||20);
   return response({contract:1,scope,filter,total:21,halaman:page,ukuran:size,baris:rows.slice((page-1)*size,page*size)});
  }
  if(fail)return response({code:'READ_UNAVAILABLE',message:'Laporan belum dapat dibaca. Coba lagi.'},503);
  return response({contract:1,scope,filter,ringkasan:summary});
 }));
});
afterEach(()=>{cleanup();vi.unstubAllGlobals();});
function open(){const qc=new QueryClient({defaultOptions:{queries:{retry:false}}});render(<QueryClientProvider client={qc}><BrowserRouter><RekapApp/></BrowserRouter></QueryClientProvider>);return qc;}

it('shows period figures separately from all-date tasks and retains a scoped CSV link',async()=>{
 open();expect(await screen.findByText('1.250,13 kg')).toBeVisible();
 expect(screen.getByText('7 lembar pemeriksaan masih terbuka')).toBeVisible();
 expect(screen.getByText('800,00 kg')).toBeVisible();expect(screen.getAllByText('Selisih -1,13 kg')).toHaveLength(20);
 expect(screen.getByRole('link',{name:'Unduh CSV'})).toHaveAttribute('href','/timbangan/ekspor.csv?dari=2026-11-09&sampai=2026-12-09');
 expect(calls.some(p=>p.includes('/selisih?')&&p.includes('batas=20'))).toBe(true);
 expect(vi.mocked(fetch).mock.calls.every(([,opts])=>!opts?.method||opts.method==='GET')).toBe(true);
});
it('asks the server only for the requested page and resets page on size change',async()=>{
 open();await screen.findByText('UJI-100');await userEvent.click(screen.getByRole('button',{name:'Berikutnya'}));
 expect(await screen.findByText('UJI-80')).toBeVisible();expect(screen.queryByText('UJI-100')).toBeNull();
 expect(location.search).toContain('halaman=2');
 await userEvent.selectOptions(screen.getByLabelText('Ditampilkan'),'10');
 await screen.findByText('UJI-100');expect(location.search).toContain('halaman=1');expect(location.search).toContain('batas=10');
 expect(calls.at(-1)).toContain('batas=10');
});
it('keeps an unavailable summary distinct from zero and recovers with retry',async()=>{
 fail=true;open();expect(await screen.findByText('Laporan belum dapat dibaca. Coba lagi.')).toBeVisible();
 expect(screen.queryByRole('heading',{name:'Aktivitas periode terpilih'})).toBeNull();
 fail=false;await userEvent.click(screen.getByRole('button',{name:'Coba lagi'}));
 expect(await screen.findByText('1.250,13 kg')).toBeVisible();
});
it('removes both report and list immediately when a subsequent read denies access',async()=>{
 open();await screen.findByText('UJI-100');deny=true;
 await userEvent.click(screen.getByRole('button',{name:'Berikutnya'}));
 expect(await screen.findByText('Akses dicabut.')).toBeVisible();expect(screen.queryByText('1.250,13 kg')).toBeNull();expect(screen.queryByText('Pihak sintetis 100')).toBeNull();expect(screen.queryByRole('link',{name:'Unduh CSV'})).toBeNull();
});
it('loads one next mobile group only after scroll and a near-bottom observation',async()=>{
 mobile=true;open();await screen.findByText('UJI-100');
 intersect([{isIntersecting:true}] as IntersectionObserverEntry[],{} as IntersectionObserver);
 expect(calls.filter(p=>p.includes('halaman=2'))).toHaveLength(0);
 fireEvent.scroll(window);intersect([{isIntersecting:true}] as IntersectionObserverEntry[],{} as IntersectionObserver);
 expect(await screen.findByText('UJI-80')).toBeVisible();expect(screen.getByText('UJI-100')).toBeVisible();
 expect(calls.filter(p=>p.includes('halaman=2'))).toHaveLength(1);
});
it('offers refresh after the canonical change stream moves, without moving existing cards',async()=>{
 open();await screen.findByText('UJI-100');
 Source.current.onmessage?.({data:JSON.stringify({n:'marker2'})});
 expect(await screen.findByRole('button',{name:'Muat ulang laporan'})).toBeVisible();expect(screen.getByText('UJI-100')).toBeVisible();
});
it('preserves period when submitting filters and resets the page',async()=>{
 history.replaceState({},'','/timbangan/laporan?halaman=2');open();await screen.findByText('UJI-80');
 await userEvent.click(screen.getByRole('button',{name:/Filter periode/}));
 fireEvent.change(screen.getByLabelText('Dari'),{target:{value:'2026-01-01'}});
 await userEvent.click(screen.getByRole('button',{name:'Terapkan periode'}));
 await waitFor(()=>expect(location.search).toContain('dari=2026-01-01'));expect(location.search).toContain('halaman=1');
 expect(await screen.findByText('UJI-100')).toBeVisible();
});

it('preserves loaded mobile pages and figures throughout routine session revalidation',async()=>{
 mobile=true;const qc=open();await screen.findByText('UJI-100');
 fireEvent.scroll(window);intersect([{isIntersecting:true}] as IntersectionObserverEntry[],{} as IntersectionObserver);
 await screen.findByText('UJI-80');
 const reads=()=>calls.filter(p=>p.includes('/rekap?')||p.includes('/selisih?')).length;
 const initial=reads();let release!:(value:Response)=>void;
 contextOverride=()=>new Promise(resolve=>{release=resolve;});
 let recheck!:Promise<void>;act(()=>{recheck=qc.refetchQueries({queryKey:['rekap-context']});});
 await waitFor(()=>expect(release).toBeTypeOf('function'));
 expect(screen.getByText('UJI-100')).toBeVisible();expect(screen.getByText('UJI-80')).toBeVisible();expect(screen.getByText('1.250,13 kg')).toBeVisible();
 await act(async()=>{release(response(context));await recheck;});
 expect(screen.getByText('UJI-100')).toBeVisible();expect(screen.getByText('UJI-80')).toBeVisible();expect(reads()).toBe(initial);
});
it.each([401,403])('clears retained snapshots when session revalidation returns %i',async(status)=>{
 const qc=open();await screen.findByText('UJI-100');
 contextOverride=async()=>response({message:'Akses sesi dicabut.'},status);
 await act(async()=>{await qc.refetchQueries({queryKey:['rekap-context']});});
 expect(await screen.findByText('Akses sesi dicabut.')).toBeVisible();expect(screen.queryByText('UJI-100')).toBeNull();expect(screen.queryByText('1.250,13 kg')).toBeNull();
 expect(qc.getQueriesData({queryKey:['rekap-data']}).every(([,data])=>data===undefined)).toBe(true);
});
it('hides a background snapshot until the session is checked without refreshing its data',async()=>{
 open();await screen.findByText('UJI-100');const initial=calls.filter(p=>p.includes('/selisih?')).length;
 Object.defineProperty(document,'visibilityState',{configurable:true,value:'hidden'});fireEvent(document,new Event('visibilitychange'));
 expect(screen.queryByText('UJI-100')).toBeNull();let release!:(value:Response)=>void;contextOverride=()=>new Promise(resolve=>{release=resolve;});
 Object.defineProperty(document,'visibilityState',{configurable:true,value:'visible'});fireEvent(document,new Event('visibilitychange'));
 await waitFor(()=>expect(release).toBeTypeOf('function'));expect(screen.queryByText('UJI-100')).toBeNull();
 await act(async()=>{release(response(context));});expect(await screen.findByText('UJI-100')).toBeVisible();
 expect(calls.filter(p=>p.includes('/selisih?'))).toHaveLength(initial);
});

it('reloads report data only when the reader explicitly accepts a change notice',async()=>{
 open();await screen.findByText('UJI-100');const reads=()=>calls.filter(p=>p.includes('/selisih?')).length;const initial=reads();
 act(()=>Source.current.onmessage?.({data:JSON.stringify({n:'marker2'})}));
 expect(await screen.findByRole('button',{name:'Muat ulang laporan'})).toBeVisible();expect(reads()).toBe(initial);
 await userEvent.click(screen.getByRole('button',{name:'Muat ulang laporan'}));
 await waitFor(()=>expect(reads()).toBe(initial+1));expect(await screen.findByText('UJI-100')).toBeVisible();
});
