import {afterEach,beforeEach,expect,it,vi} from 'vitest';
import {render,screen,cleanup,fireEvent} from '@testing-library/react';
import {BrowserRouter,Routes,Route} from 'react-router-dom';
import {readFileSync} from 'node:fs';
import {URL as NodeURL} from 'node:url';
import {PersistentShell} from './PersistentShell';
import {TeraFlowShell} from './TeraFlowShell';
import {keepRootWithinPwaScope} from '../app/pwa-root';
let stopRootGuard:()=>void;
const entry=readFileSync(new NodeURL('../app/main.tsx',import.meta.url),'utf8');
const basename=entry.match(/<BrowserRouter\b[^>]*\bbasename="([^"]+)"/)![1];
const manifest=JSON.parse(readFileSync(new NodeURL('../../../app/timbangan/static/manifest.json',import.meta.url),'utf8'));
const context={nama:'Operator Sintetis',peran:'Petugas Timbang',scope:'synthetic-company-a',navigasi:[{href:'/timbangan/',label:'Beranda'},{href:'/timbangan/tiket',label:'Tiket Aktif'},{href:'/timbangan/transaksi',label:'Riwayat'}]};
const html='<html><head><meta name="teraflow-shell-navigation" content="1"></head><body><script type="module" src="/bundle.js"></script></body></html>';
function Page({path,title}:{path:string;title:string}){return <TeraFlowShell context={context} activePath={path} title={title} subtitle="Sintetis"><main><h1>{title}</h1></main></TeraFlowShell>;}
function start(){return render(<BrowserRouter useTransitions={false} basename={basename}><PersistentShell><Routes><Route path="/" element={<Page path="/timbangan/" title="Beranda Sintetis"/>}/><Route path="/tiket" element={<Page path="/timbangan/tiket" title="Tiket Sintetis"/>}/><Route path="/transaksi" element={<Page path="/timbangan/transaksi" title="Riwayat Sintetis"/>}/></Routes></PersistentShell></BrowserRouter>);}
beforeEach(()=>{history.replaceState({idx:0},'','/timbangan/tiket');stopRootGuard=keepRootWithinPwaScope();document.head.innerHTML='<meta name="teraflow-shell-navigation" content="1"><script type="module" src="/bundle.js"></script>';vi.stubGlobal('scrollTo',vi.fn());vi.stubGlobal('fetch',vi.fn(async(raw:string)=>String(raw).includes('/api/')?new Response(JSON.stringify(context),{headers:{'content-type':'application/json'}}):new Response(html,{headers:{'content-type':'text/html','X-TeraFlow-Frontend':new URL(String(raw),location.origin).pathname==='/timbangan/'?'react-beranda-v1':'react-operator-v1'}})));});
afterEach(()=>{cleanup();stopRootGuard();localStorage.removeItem('synthetic-pwa-draft');sessionStorage.removeItem('synthetic-pwa-queue');vi.restoreAllMocks();vi.unstubAllGlobals();});
it('keeps the Beranda click inside the actual manifest scope without reloading the sidebar',async()=>{
 start();const nav=document.querySelector('#menu-timbang')!;const link=nav.querySelector<HTMLAnchorElement>('a[href="/timbangan/"]')!;
 const push=vi.spyOn(history,'pushState');fireEvent.click(link);await screen.findByRole('heading',{name:'Beranda Sintetis'});
 console.info('PWA_SCOPE_ENTRY',JSON.stringify({basename,path:location.pathname,scope:manifest.scope,title:document.title}));
 expect(location.pathname).toBe('/timbangan/');expect(location.pathname.startsWith(manifest.scope)).toBe(true);
 expect(document.querySelector('#menu-timbang')).toBe(nav);expect(link).toHaveAttribute('aria-current','page');
 for(const call of push.mock.calls){const target=new URL(String(call[2]),location.origin);expect(target.origin).toBe(location.origin);expect(target.pathname.startsWith(manifest.scope)).toBe(true);}
 expect(vi.mocked(fetch).mock.calls.every(([,init])=>!init?.method||init.method==='GET')).toBe(true);
});

it.each(['.tf-bottom','.pd-crumb'])('keeps the %s Home entry inside scope with the same shell',async selector=>{
 start();const nav=document.querySelector('#menu-timbang');fireEvent.click(document.querySelector(selector+' a[href="/timbangan/"]')!);await screen.findByRole('heading',{name:'Beranda Sintetis'});expect(location.pathname).toBe('/timbangan/');expect(document.querySelector('#menu-timbang')).toBe(nav);
});
it('canonicalizes a bare-root entry without losing state, query/hash, drafts or history length',()=>{
 const state={idx:3,key:'synthetic-entry',usr:{returnTo:'/timbangan/tiket'}};history.replaceState(state,'','/timbangan?from=old#same');localStorage.setItem('synthetic-pwa-draft','unchanged');sessionStorage.setItem('synthetic-pwa-queue','pending');const length=history.length;
 const stop=keepRootWithinPwaScope();stop();expect(location.pathname).toBe('/timbangan/');expect(location.search).toBe('?from=old');expect(location.hash).toBe('#same');expect(history.state).toEqual(state);expect(history.length).toBe(length);expect(localStorage.getItem('synthetic-pwa-draft')).toBe('unchanged');expect(sessionStorage.getItem('synthetic-pwa-queue')).toBe('pending');expect(fetch).not.toHaveBeenCalled();
});
it('handles Back to an old bare-root entry before the trailing-slash router, then Forward',async()=>{
 const old={idx:0,key:'legacy-home',usr:{kept:true}};history.replaceState(old,'','/timbangan?legacy=1#old');history.pushState({idx:1,key:'ticket',usr:null},'','/timbangan/tiket');start();await screen.findByRole('heading',{name:'Tiket Sintetis'});const nav=document.querySelector('#menu-timbang'),length=history.length;
 history.back();await screen.findByRole('heading',{name:'Beranda Sintetis'});expect(location.pathname).toBe('/timbangan/');expect(location.search).toBe('?legacy=1');expect(location.hash).toBe('#old');expect(history.state).toEqual(old);expect(history.length).toBe(length);expect(document.querySelector('#menu-timbang')).toBe(nav);
 history.forward();await screen.findByRole('heading',{name:'Tiket Sintetis'});expect(location.pathname).toBe('/timbangan/tiket');expect(document.querySelector('#menu-timbang')).toBe(nav);
});
it('keeps a normal Home → History → Back/Forward sequence in scope without remounting navigation',async()=>{
 history.replaceState({idx:0},'','/timbangan/');start();await screen.findByRole('heading',{name:'Beranda Sintetis'});const nav=document.querySelector('#menu-timbang');fireEvent.click(nav!.querySelector('a[href="/timbangan/transaksi"]')!);await screen.findByRole('heading',{name:'Riwayat Sintetis'});history.back();await screen.findByRole('heading',{name:'Beranda Sintetis'});expect(location.pathname).toBe('/timbangan/');history.forward();await screen.findByRole('heading',{name:'Riwayat Sintetis'});expect(location.pathname).toBe('/timbangan/transaksi');expect(document.querySelector('#menu-timbang')).toBe(nav);
});
it('does not broaden the scope or rewrite another path',()=>{
 for(const path of ['/','/timbangan-other?x=1','/timbangan/tiket?tab=partai','/timbangan/masuk?next=%2Ftimbangan%2F']){history.replaceState({idx:0},'',path);const before=location.href,state=history.state;const stop=keepRootWithinPwaScope();stop();expect(location.href).toBe(before);expect(history.state).toEqual(state);}
 expect(manifest.scope).toBe('/timbangan/');expect(manifest.start_url).toBe('/timbangan/');
});
