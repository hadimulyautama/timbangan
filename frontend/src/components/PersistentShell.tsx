import {useCallback,useEffect,useLayoutEffect,useRef,useState,type ReactNode} from 'react';
import {useLocation,useNavigate,useNavigationType} from 'react-router-dom';
import {ApiError,read,type Context} from '../api/antrean';
import {ShellFrame,ShellRegistry,type ShellConfig,type ShellContext} from './TeraFlowShell';
const markers:Record<string,string>={'/timbangan/':'react-beranda-v1','/timbangan/tiket':'react-operator-v1','/timbangan/transaksi':'react-operator-v1','/timbangan/laporan':'react-rekap-v1','/timbangan/pengaturan':'react-pengaturan-v1'};
const readPath=(url:URL)=>url.pathname==='/timbangan'?'/timbangan/':url.pathname;
function renderer(url:URL){return readPath(url)==='/timbangan/tiket'&&url.searchParams.getAll('tab').at(-1)==='partai'?'react-antrean-v1':markers[readPath(url)];}
/** Only main read screens share this lifetime. Forms, devices, legacy queues,
 * downloads and route-specific Native lifecycle stay with the browser. */
export function isReadScreen(url:URL){
 if(!Object.hasOwn(markers,readPath(url))||url.searchParams.has('mode')||url.hash)return false;
 // System is a read-only category; all settings forms retain Native lifetime.
 if(url.pathname==='/timbangan/pengaturan'&&url.searchParams.getAll('bagian').some(Boolean)&&url.searchParams.getAll('bagian').at(-1)!=='sistem')return false;
 if(url.pathname==='/timbangan/laporan'&&url.searchParams.getAll('tab').some(t=>t!=='rekap'&&t!==''))return false;
 return true;
}
function chrome(c:ShellContext):ShellContext{return {nama:c.nama,peran:c.peran,scope:c.scope,navigasi:c.navigasi};}
export function compatibleReadDocument(url:URL,response:Response,source:string,current:Document=document){
 if(!response.ok||!response.headers.get('content-type')?.includes('text/html')||response.headers.get('X-TeraFlow-Frontend')!==renderer(url))return false;
 const next=new DOMParser().parseFromString(source,'text/html');
 if(next.querySelector('meta[name="teraflow-shell-navigation"]')?.getAttribute('content')!=='1')return false;
 const module=(d:Document)=>d.querySelector('script[type="module"][src]')?.getAttribute('src');
 return !!module(current)&&module(current)===module(next);
}
export function PersistentShell({children}:{children:ReactNode}){
 const location=useLocation(),navigationType=useNavigationType(),navigate=useNavigate();
 const [config,setConfig]=useState<ShellConfig&{entry?:string}>({activePath:'/timbangan/',title:'TeraFlow',subtitle:''});
 const [pending,setPending]=useState(false),[error,setError]=useState('');
 const latest=useRef(config),flight=useRef<AbortController|null>(null),positions=useRef(new Map<string,number>()),restored=useRef(''),entry=useRef(location.key);latest.current=config;
 const register=useCallback((next:ShellConfig)=>setConfig(previous=>{
  const context=next.context||(next.loading?previous.context:undefined);
  const value={...next,entry:location.key,context,openTickets:context?(next.openTickets??previous.openTickets):0};
  return JSON.stringify(previous)===JSON.stringify(value)?previous:value;
 }),[location.key]);
 useEffect(()=>()=>flight.current?.abort(),[]);
 useEffect(()=>{
  const old=history.scrollRestoration;history.scrollRestoration='manual';
  const save=()=>{if(latest.current.entry===entry.current&&!latest.current.loading)positions.current.set(entry.current,window.scrollY);};
  window.addEventListener('scroll',save,{passive:true});window.addEventListener('popstate',save);
  return()=>{history.scrollRestoration=old;window.removeEventListener('scroll',save);window.removeEventListener('popstate',save);};
 },[]);
 useLayoutEffect(()=>{
  entry.current=location.key;restored.current='';flight.current?.abort();flight.current=null;setPending(false);setError('');
 },[location.key]);
 useLayoutEffect(()=>{
  document.title=config.title+' · TeraFlow';
  if(config.entry!==location.key||config.loading||restored.current===location.key)return;
  restored.current=location.key;
  const top=navigationType==='POP'?(positions.current.get(location.key)||0):0;
  window.scrollTo({top,left:0,behavior:'instant'});
 },[config.entry,config.loading,config.title,location.key,navigationType]);
 useEffect(()=>{
  const click=(event:MouseEvent)=>{
   if(event.defaultPrevented||event.button!==0||event.metaKey||event.ctrlKey||event.shiftKey||event.altKey)return;
   const link=event.target instanceof Element?event.target.closest<HTMLAnchorElement>('a[href]'):null;
   if(!link||link.target||link.hasAttribute('download')||link.hasAttribute('data-unduh'))return;
   const target=new URL(link.href,window.location.href),current=new URL(window.location.href);
   if(target.origin!==current.origin||!isReadScreen(current)||!isReadScreen(target))return;
   if(document.querySelector('meta[name="teraflow-shell-navigation"]')?.getAttribute('content')!=='1')return;
   const previous=latest.current.context;
   if(!previous?.scope||!previous.navigasi.some(n=>n.href===readPath(target)))return;
   event.preventDefault();flight.current?.abort();
   if(target.href===current.href){setPending(false);setError('');return;}
   const abort=new AbortController();flight.current=abort;setPending(true);setError('');
   void(async()=>{
    try{
     // The official HTML decision preserves server flags, session gates and
     // bundle compatibility. A Native page or updated bundle gets a real load.
     const response=await fetch(target.pathname+target.search,{credentials:'same-origin',cache:'no-store',redirect:'manual',signal:abort.signal,headers:{Accept:'text/html'}});
     if(response.status>=500)throw new Error('Read navigation unavailable');
     const source=await response.text();if(abort.signal.aborted)return;
     if(!compatibleReadDocument(target,response,source)){window.location.assign(target.href);return;}
     const verified=await read<Context>('konteks',abort.signal,previous.scope);
     if(abort.signal.aborted)return;
     if(!verified.scope||!Array.isArray(verified.navigasi)||verified.scope!==previous.scope||!verified.navigasi.some(n=>n.href===readPath(target)))throw new ApiError(409,'Sesi berubah. Periksa sesi sebelum melanjutkan.');
     setConfig(old=>({...old,context:chrome(verified)}));
     positions.current.set(entry.current,window.scrollY);
     navigate((readPath(target).slice('/timbangan'.length)||'/')+target.search);
    }catch(reason){
     if(abort.signal.aborted)return;
     if(reason instanceof ApiError&&[401,403,409].includes(reason.status)){window.location.assign(target.href);return;}
     setError('Halaman belum dapat dibuka. Periksa koneksi, lalu pilih menu lagi.');
    }finally{if(flight.current===abort){flight.current=null;setPending(false);}}
   })();
  };
  document.addEventListener('click',click);return()=>document.removeEventListener('click',click);
 },[navigate]);
 return <ShellRegistry.Provider value={register}><ShellFrame {...config}>
  {pending&&<div className="tf-navigation-status" role="status">Membuka halaman…</div>}
  {error&&<div className="tf-navigation-status tf-navigation-status--error" role="alert">{error}</div>}
  {children}
 </ShellFrame></ShellRegistry.Provider>;
}
