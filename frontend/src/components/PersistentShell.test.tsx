import {afterEach,beforeEach,expect,it,vi} from 'vitest';
import {render,screen,cleanup,fireEvent,waitFor} from '@testing-library/react';
import {BrowserRouter,Routes,Route} from 'react-router-dom';
import {PersistentShell,isReadScreen,compatibleReadDocument} from './PersistentShell';
import {TeraFlowShell} from './TeraFlowShell';
const context={nama:'Operator sintetis',peran:'Admin',scope:'company41-actor1',navigasi:[['/timbangan/','Beranda'],['/timbangan/tiket','Tiket Aktif'],['/timbangan/transaksi','Riwayat Timbang'],['/timbangan/laporan','Laporan'],['/timbangan/pengaturan','Pengaturan']].map(([href,label])=>({href,label}))};
const doc=(module='/bundle.js',flag='1')=>`<html><head><meta name="teraflow-shell-navigation" content="${flag}"></head><body><div id="root"></div><script type="module" src="${module}"></script></body></html>`;
const response=(body:unknown,status=200)=>new Response(JSON.stringify(body),{status,headers:{'content-type':'application/json'}});
function Page({path,title,loading=false,empty=false}:{path:string;title:string;loading?:boolean;empty?:boolean}){return <TeraFlowShell context={empty?undefined:context} loading={loading} activePath={path} title={title} subtitle="Synth"><main><h1>{title}</h1></main></TeraFlowShell>;}
function start(){return render(<BrowserRouter basename="/timbangan"><PersistentShell><Routes><Route path="/" element={<Page path="/timbangan/" title="Awal"/>}/><Route path="/tiket" element={<Page path="/timbangan/tiket" title="Tiket sintetis"/>}/><Route path="/transaksi" element={<Page path="/timbangan/transaksi" title="Riwayat sintetis"/>}/></Routes></PersistentShell></BrowserRouter>);}
beforeEach(()=>{
 history.replaceState({},'','/timbangan/');localStorage.clear();document.head.innerHTML='<meta name="teraflow-shell-navigation" content="1"><script type="module" src="/bundle.js"></script>';
 vi.stubGlobal('scrollTo',vi.fn());vi.stubGlobal('fetch',vi.fn(async(raw:string)=>raw.includes('/api/')?response(context):new Response(doc(),{headers:{'content-type':'text/html','X-TeraFlow-Frontend':raw.startsWith('/timbangan/tiket')||raw.startsWith('/timbangan/transaksi')?'react-operator-v1':'react-beranda-v1'}})));
});
afterEach(()=>{cleanup();vi.unstubAllGlobals();});
it('keeps the same menu and label nodes on official read navigation, without a document reload',async()=>{
 start();const nav=document.querySelector('#menu-timbang')!,link=nav.querySelector<HTMLAnchorElement>('a[href="/timbangan/tiket"]')!,label=link.querySelector('.bawah__teks');
 fireEvent.click(link);await screen.findByRole('heading',{name:'Tiket sintetis'});
 expect(location.pathname).toBe('/timbangan/tiket');expect(document.querySelector('#menu-timbang')).toBe(nav);expect(link.querySelector('.bawah__teks')).toBe(label);expect(link).toHaveAttribute('aria-current','page');expect(document.querySelectorAll('#menu-timbang a[aria-current=page]')).toHaveLength(1);
 expect(fetch).toHaveBeenCalledWith('/timbangan/tiket',expect.objectContaining({credentials:'same-origin',redirect:'manual',cache:'no-store'}));expect(fetch).toHaveBeenCalledWith('/timbangan/api/v1/antrean/konteks',expect.objectContaining({headers:expect.objectContaining({'X-TeraFlow-Scope':context.scope})}));
});
it('retains chrome during pending loads, but clears identity and permitted links on a rejected/hidden page',()=>{
 const view=render(<BrowserRouter basename="/timbangan"><PersistentShell><Page path="/timbangan/" title="Awal"/></PersistentShell></BrowserRouter>);const nav=document.querySelector('#menu-timbang');
 view.rerender(<BrowserRouter basename="/timbangan"><PersistentShell><Page path="/timbangan/tiket" title="Menunggu" loading empty/></PersistentShell></BrowserRouter>);expect(document.querySelector('#menu-timbang')).toBe(nav);expect(nav?.querySelectorAll('a')).toHaveLength(5);
 view.rerender(<BrowserRouter basename="/timbangan"><PersistentShell><Page path="/timbangan/tiket" title="Ditolak" empty/></PersistentShell></BrowserRouter>);expect(nav?.querySelectorAll('a')).toHaveLength(0);expect(screen.queryByText('Operator sintetis')).toBeNull();
});
it('ignores a late first click after the next click wins',async()=>{
 let finish:((r:Response)=>void)|undefined;
 vi.mocked(fetch).mockImplementation(async raw=>String(raw)==='/timbangan/tiket'?new Promise(r=>{finish=r;}):String(raw).includes('/api/')?response(context):new Response(doc(),{headers:{'content-type':'text/html','X-TeraFlow-Frontend':'react-operator-v1'}}));start();
 fireEvent.click(document.querySelector('#menu-timbang a[href="/timbangan/tiket"]')!);await waitFor(()=>expect(finish).toBeDefined());fireEvent.click(document.querySelector('#menu-timbang a[href="/timbangan/transaksi"]')!);await screen.findByRole('heading',{name:'Riwayat sintetis'});finish!(new Response(doc(),{headers:{'content-type':'text/html','X-TeraFlow-Frontend':'react-operator-v1'}}));await new Promise(r=>setTimeout(r,0));expect(location.pathname).toBe('/timbangan/transaksi');
});
it('keeps old content and menu on network failure; retry uses only reads',async()=>{
 vi.mocked(fetch).mockRejectedValueOnce(new TypeError('synthetic offline'));start();const nav=document.querySelector('#menu-timbang');fireEvent.click(nav!.querySelector('a[href="/timbangan/tiket"]')!);await screen.findByRole('alert');expect(location.pathname).toBe('/timbangan/');expect(document.querySelector('#menu-timbang')).toBe(nav);expect(screen.getByRole('heading',{name:'Awal'})).toBeVisible();fireEvent.click(nav!.querySelector('a[href="/timbangan/tiket"]')!);await screen.findByRole('heading',{name:'Tiket sintetis'});expect(screen.queryByRole('alert')).toBeNull();
});
it('excludes forms, Native override, downloads/hash and non-read settings/report tabs',()=>{
 for(const path of ['/timbangan/tiket/1','/timbangan/timbang/BEBAS','/timbangan/transaksi?mode=native','/timbangan/pengaturan?bagian=akun','/timbangan/pengaturan?bagian=operasional','/timbangan/pengaturan?bagian=sistem&mode=native','/timbangan/pengaturan?bagian=sistem&bagian=akun','/timbangan/laporan?tab=pemeriksaan','/timbangan/transaksi#row','/timbangan/keluar','/timbangan/ekspor.csv'])expect(isReadScreen(new URL(path,location.origin))).toBe(false);
 for(const path of ['/timbangan/','/timbangan/pengaturan?bagian=sistem','/timbangan/pengaturan?bagian=akun&bagian=sistem','/timbangan/tiket?tab=partai','/timbangan/laporan?tab=rekap','/timbangan/transaksi?cari=uji'])expect(isReadScreen(new URL(path,location.origin))).toBe(true);
});
it('requires the exact server renderer, matching bundle, HTML response and enabled flags',()=>{
 const u=new URL('/timbangan/tiket',location.origin),good=new Response('',{headers:{'content-type':'text/html','X-TeraFlow-Frontend':'react-operator-v1'}});
 expect(compatibleReadDocument(u,good,doc())).toBe(true);expect(compatibleReadDocument(u,good,doc('/new.js'))).toBe(false);expect(compatibleReadDocument(u,good,doc('/bundle.js','0'))).toBe(false);expect(compatibleReadDocument(u,new Response('',{headers:{'content-type':'text/html'}}),doc())).toBe(false);expect(compatibleReadDocument(u,new Response('',{status:403}),doc())).toBe(false);
});
it('respects modifier clicks and the rollback navigation flag',()=>{
 start();const link=document.querySelector('#menu-timbang a[href="/timbangan/tiket"]')!;fireEvent.click(link,{ctrlKey:true});expect(fetch).not.toHaveBeenCalled();document.querySelector('meta[name="teraflow-shell-navigation"]')?.setAttribute('content','0');fireEvent.click(link);expect(fetch).not.toHaveBeenCalled();
});
it('retains content on an HTTP 503 HTML response instead of reloading the sidebar',async()=>{
 vi.mocked(fetch).mockResolvedValueOnce(new Response('Unavailable',{status:503}));start();const nav=document.querySelector('#menu-timbang');fireEvent.click(nav!.querySelector('a[href="/timbangan/tiket"]')!);await screen.findByRole('alert');expect(document.querySelector('#menu-timbang')).toBe(nav);expect(location.pathname).toBe('/timbangan/');
});
it('keeps a mounted form input and action key through chrome updates',()=>{
 const form=<main><form method="post"><input aria-label="Bobot sintetis" defaultValue="123.5"/><input type="hidden" name="kunci" value="synthetic-intent" readOnly/></form></main>;
 const Page=({title}:{title:string})=><TeraFlowShell context={context} activePath="/timbangan/tiket" title={title} subtitle="Synt">{form}</TeraFlowShell>;
 const view=render(<BrowserRouter basename="/timbangan"><PersistentShell><Page title="Awal"/></PersistentShell></BrowserRouter>);const input=screen.getByRole('textbox',{name:'Bobot sintetis'});fireEvent.change(input,{target:{value:'456.75'}});view.rerender(<BrowserRouter basename="/timbangan"><PersistentShell><Page title="Metadata diperbarui"/></PersistentShell></BrowserRouter>);expect(screen.getByRole('textbox',{name:'Bobot sintetis'})).toBe(input);expect(input).toHaveValue('456.75');expect(document.querySelector('input[name=kunci]')).toHaveValue('synthetic-intent');
});
it('honors the separate official Partai renderer inside the same Tiket screen',()=>{
 const u=new URL('/timbangan/tiket?tab=partai',location.origin),r=new Response('',{headers:{'content-type':'text/html','X-TeraFlow-Frontend':'react-antrean-v1'}});expect(compatibleReadDocument(u,r,doc())).toBe(true);expect(compatibleReadDocument(new URL('/timbangan/tiket',location.origin),r,doc())).toBe(false);
});

it('recognizes the router Home alias without broadening any other route',()=>{
 const u=new URL('/timbangan',location.origin),r=new Response('',{headers:{'content-type':'text/html','X-TeraFlow-Frontend':'react-beranda-v1'}});expect(isReadScreen(u)).toBe(true);expect(compatibleReadDocument(u,r,doc())).toBe(true);expect(isReadScreen(new URL('/timbangan?mode=native',location.origin))).toBe(false);expect(isReadScreen(new URL('/timbangan-other',location.origin))).toBe(false);
});
