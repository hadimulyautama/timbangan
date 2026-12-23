import {afterEach,expect,it,vi} from 'vitest';
import {render,screen,cleanup,waitFor,fireEvent} from '@testing-library/react';
import {MemoryRouter} from 'react-router-dom';
import {QueryClient,QueryClientProvider} from '@tanstack/react-query';
import {AuditPage} from './AuditPage';
import {fixture} from './audit.fixture';
const clients:QueryClient[]=[];
function start(){const client=new QueryClient({defaultOptions:{queries:{retry:false}}});clients.push(client);return render(<QueryClientProvider client={client}><MemoryRouter initialEntries={['/audit?cari=SINTETIS%20%26%20B']}><AuditPage/></MemoryRouter></QueryClientProvider>);}
afterEach(()=>{cleanup();clients.splice(0).forEach(c=>c.clear());vi.restoreAllMocks();vi.unstubAllGlobals();});
it('preserves the Native GET filters, pagination, historical actors and exact before/after text',async()=>{
 vi.stubGlobal('fetch',vi.fn(async()=>new Response(JSON.stringify(fixture()),{headers:{'content-type':'application/json'}})));start();
 await screen.findByText('SINTETIS-1');expect(screen.getByLabelText('Cari')).toHaveValue('SINTETIS & B');expect(screen.getByLabelText('Aksi')).toHaveValue('KOREKSI');expect(screen.getByLabelText('Oleh')).toHaveValue('41');
 const form=document.querySelector('form.saring')!;expect(form).toHaveAttribute('method','get');expect(form).toHaveAttribute('action','/timbangan/audit');expect(form.querySelector('button')).toHaveTextContent('Terapkan');
 expect(screen.getByRole('link',{name:'Berikutnya'})).toHaveAttribute('href',fixture().berikutnya);expect(screen.getByText('akun dihapus')).toBeInTheDocument();
 expect(screen.getByText('13990.5')).toBeInTheDocument();expect(screen.getByText('0.0858')).toBeInTheDocument();expect(screen.getByText('<img src=x onerror=alert(1)>')).toBeInTheDocument();expect(document.querySelector('main img')).toBeNull();
 expect(document.querySelector('main textarea,main input[type=password]')).toBeNull();
 expect(vi.mocked(fetch).mock.calls.every(([,options])=>!options?.method||options.method==='GET')).toBe(true);
});
it('empty audit keeps the same filter form and empty-state wording',async()=>{
 const v=fixture();v.baris=[];v.total=0;v.berikutnya=null;vi.stubGlobal('fetch',vi.fn(async()=>new Response(JSON.stringify(v),{headers:{'content-type':'application/json'}})));start();
 await screen.findByText('Tidak ada jejak pada rentang dan saringan ini.');expect(screen.getByRole('button',{name:'Terapkan'})).toBeInTheDocument();expect(screen.queryByRole('table')).toBeNull();
});
it('outage offers explicit Native fallback with the current search preserved',async()=>{
 vi.stubGlobal('fetch',vi.fn(async()=>new Response('{}',{status:503,headers:{'content-type':'application/json'}})));start();
 const link=await screen.findByRole('link',{name:'Buka jejak audit lama'});expect(link).toHaveAttribute('href','/timbangan/audit?hal=1&per_halaman=20&cari=SINTETIS+%26+B&mode=native');expect(screen.getByRole('button',{name:'Coba lagi'})).toBeInTheDocument();
});
it('revoked access clears previously loaded rows and does not offer a data fallback',async()=>{
 let status=200;vi.stubGlobal('fetch',vi.fn(async()=>new Response(JSON.stringify(status===200?fixture():{}),{status,headers:{'content-type':'application/json'}})));start();await screen.findByText('SINTETIS-1');status=403;fireEvent(window,new Event('pageshow'));
 await screen.findByRole('link',{name:'Periksa sesi'});await waitFor(()=>expect(screen.queryByText('SINTETIS-1')).toBeNull());expect(screen.queryByRole('link',{name:'Buka jejak audit lama'})).toBeNull();
});
it('keeps the frame while size changes reset page and preserve active filters',async()=>{
 vi.stubGlobal('fetch',vi.fn(async input=>{const q=new URL(String(input),'http://uji').searchParams,v=fixture();v.per_halaman=Number(q.get('per_halaman')) as typeof v.per_halaman;v.halaman=Number(q.get('hal'));v.filter={...v.filter,...Object.fromEntries(['aksi','oleh','cari'].map(k=>[k,q.get(k)||'']))};return new Response(JSON.stringify(v),{headers:{'content-type':'application/json'}});}));start();await screen.findByText('SINTETIS-1');const header=document.querySelector('header.bar');
 fireEvent.change(screen.getByLabelText('Jumlah data per halaman'),{target:{value:'100'}});
 await waitFor(()=>expect(screen.getByLabelText('Jumlah data per halaman')).toHaveValue('100'));await screen.findByText('SINTETIS-1');
 expect(document.querySelector('header.bar')).toBe(header);expect(screen.getByLabelText('Cari')).toHaveValue('SINTETIS & B');
 const calls=vi.mocked(fetch).mock.calls.map(([u])=>new URL(String(u),'http://uji'));expect(calls.at(-1)!.searchParams.get('hal')).toBe('1');expect(calls.at(-1)!.searchParams.get('per_halaman')).toBe('100');
 expect([...screen.getByLabelText('Jumlah data per halaman').querySelectorAll('option')].map(o=>o.value)).toEqual(['10','20','50','100']);
});
it('does not overwrite filter text typed while the first response is pending',async()=>{
 let done!:(r:Response)=>void;vi.stubGlobal('fetch',vi.fn(()=>new Promise<Response>(resolve=>{done=resolve;})));start();fireEvent.change(screen.getByLabelText('Cari'),{target:{value:'isian belum diterapkan'}});
 done(new Response(JSON.stringify(fixture()),{headers:{'content-type':'application/json'}}));await screen.findByText('SINTETIS-1');expect(screen.getByLabelText('Cari')).toHaveValue('isian belum diterapkan');
});
it('does not append on mount; mobile next-page outage keeps cards and retries the same page',async()=>{
 vi.stubGlobal('matchMedia',()=>({matches:true,addEventListener:vi.fn(),removeEventListener:vi.fn()}));
 const observers:{active:boolean;callback:(entries:{isIntersecting:boolean}[])=>void}[]=[];
 vi.stubGlobal('IntersectionObserver',class{entry:{active:boolean;callback:(entries:{isIntersecting:boolean}[])=>void};constructor(callback:(entries:{isIntersecting:boolean}[])=>void){this.entry={active:true,callback};observers.push(this.entry);}observe(){}disconnect(){this.entry.active=false;}});
 let failed=false;const pages:number[]=[];
 vi.stubGlobal('fetch',vi.fn(async input=>{const q=new URL(String(input),'http://uji').searchParams,page=Number(q.get('hal')||1);pages.push(page);if(page===2&&!failed){failed=true;return new Response('{}',{status:503});}const v=fixture();v.total=41;v.halaman=page;v.baris=Array.from({length:20},(_,i)=>({...v.baris[0],id:100-(page-1)*20-i}));v.berikutnya='/timbangan/audit?hal='+(page+1)+'&per_halaman=20';return new Response(JSON.stringify(v),{headers:{'content-type':'application/json'}});}));
 start();await waitFor(()=>expect(document.querySelectorAll('article[data-audit-id]')).toHaveLength(20));const near=()=>observers.filter(o=>o.active).forEach(o=>o.callback([{isIntersecting:true}]));
 near();expect(pages).toEqual([1]);fireEvent.wheel(window,{deltaY:1000});near();
 await screen.findByRole('button',{name:'Coba lagi'});expect(document.querySelectorAll('article[data-audit-id]')).toHaveLength(20);fireEvent.click(screen.getByRole('button',{name:'Coba lagi'}));
 await waitFor(()=>expect(document.querySelectorAll('article[data-audit-id]')).toHaveLength(40));expect(pages).toEqual([1,2,2]);expect(new Set([...document.querySelectorAll('[data-audit-id]')].map(e=>e.getAttribute('data-audit-id'))).size).toBe(40);
});
it('a late response for an old page size cannot replace the newer choice',async()=>{
 let late!:(r:Response)=>void;
 vi.stubGlobal('fetch',vi.fn(async input=>{const q=new URL(String(input),'http://uji').searchParams,n=Number(q.get('per_halaman')),v=fixture();v.per_halaman=n as typeof v.per_halaman;v.baris[0].objek='SIZE-'+n;if(n===50)return new Promise<Response>(resolve=>{late=resolve;});return new Response(JSON.stringify(v),{headers:{'content-type':'application/json'}});}));start();await screen.findByText('SIZE-20');
 fireEvent.change(screen.getByLabelText('Jumlah data per halaman'),{target:{value:'50'}});await waitFor(()=>expect(late).toBeTypeOf('function'));
 fireEvent.change(screen.getByLabelText('Jumlah data per halaman'),{target:{value:'100'}});await screen.findByText('SIZE-100');const old=fixture();old.per_halaman=50;old.baris[0].objek='STALE-50';late(new Response(JSON.stringify(old),{headers:{'content-type':'application/json'}}));
 await waitFor(()=>expect(screen.getByText('SIZE-100')).toBeInTheDocument());expect(screen.queryByText('STALE-50')).toBeNull();expect(screen.getByLabelText('Jumlah data per halaman')).toHaveValue('100');
});
