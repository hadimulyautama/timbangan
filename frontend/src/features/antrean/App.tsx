import {useEffect,useLayoutEffect,useRef,useState} from 'react';
import {useSearchParams} from 'react-router-dom';
import {useInfiniteQuery,useQuery,useQueryClient} from '@tanstack/react-query';
import {useForm} from 'react-hook-form';
import {Alert,Button,Form,Nav,Offcanvas,Spinner} from 'react-bootstrap';
import {requiresNative} from './legacyWork';
import {ApiError,read,filters,query,detail,rememberReturn,kg,unique,type Context,type Page,type Filters} from '../../api/antrean';

function useMobile(){const [mobile,set]=useState(()=>matchMedia('(max-width: 767px)').matches);useEffect(()=>{const m=matchMedia('(max-width: 767px)');const change=()=>set(m.matches);m.addEventListener('change',change);return()=>m.removeEventListener('change',change);},[]);return mobile;}
function Failure({error,retry}:{error:Error;retry:()=>void}){
 const auth=error instanceof ApiError&&[401,403,409].includes(error.status);
 return <Alert variant="warning" role="alert"><p>{error.message}</p>{auth?<a className="btn btn-primary" href={'/timbangan/masuk?next='+encodeURIComponent(location.pathname+location.search)}>Periksa sesi</a>:<Button variant="outline-primary" onClick={retry}>Coba lagi</Button>}</Alert>;
}
export function App(){
 const qc=useQueryClient();const [visible,setVisible]=useState(document.visibilityState==='visible');const [params,setParams]=useSearchParams();const f=filters(params);const mobile=useMobile();
 const [menu,setMenu]=useState(false);const [verified,setVerified]=useState(false);const [verifiedScope,setVerifiedScope]=useState<string>();const [changed,setChanged]=useState(false);const stamp=useRef<string|null>(null);const [dark,setDark]=useState(()=>{try{return localStorage.getItem('pd.tema.timbang')==='dark';}catch{return false;}});
 const context=useQuery({queryKey:['context'],queryFn:({signal})=>read<Context>('konteks',signal),retry:false,refetchInterval:visible?15000:false,refetchIntervalInBackground:false,refetchOnWindowFocus:'always',staleTime:0});
 const scope=context.data?.scope;
 useEffect(()=>{if(context.data?.versi&&'serviceWorker' in navigator)void navigator.serviceWorker.register('/timbangan/sw.js?v='+encodeURIComponent(context.data.versi),{scope:'/timbangan/'}).catch(()=>{});},[context.data?.versi]);
 useEffect(()=>{
  let current=true;const abort=new AbortController();
  if(context.isSuccess&&!context.isFetching&&context.data){
   const ctx=context.data;
   void requiresNative(ctx.akun).then(async needed=>{
    if(!current)return;
    if(needed){const u=new URL(location.href);u.searchParams.set('mode','native');location.replace(u.pathname+u.search);return;}
    // Seed freshness BEFORE the first data request. A marker obtained after
    // a read cannot prove that the returned page includes that commit.
    let marker:string|null=null;
    try{const r=await fetch('/timbangan/keadaan',{credentials:'same-origin',cache:'no-store',redirect:'error',signal:abort.signal});if(r.ok){const j=await r.json();if(typeof j.n==='string')marker=j.n;}}catch{}
    if(!current)return;
    if(verified&&verifiedScope===ctx.scope&&marker&&(stamp.current===null||stamp.current!==marker))setChanged(true);
    stamp.current=marker;setVerifiedScope(ctx.scope);setVerified(true);
   });
  }
  if(context.isError)setVerified(false);
  return()=>{current=false;abort.abort();};
 },[context.isSuccess,context.isFetching,context.isError,context.dataUpdatedAt]);
 const authorized=visible&&verified&&verifiedScope===scope&&!!scope&&!context.isError;
 // Hide operational data immediately when backgrounded. Revalidate the canonical
 // identity before showing a restored/bfcache page; never persist ticket data.
 useEffect(()=>{const check=()=>{const v=document.visibilityState==='visible';setVisible(v);setVerified(false);qc.cancelQueries({queryKey:['partai']});qc.removeQueries({queryKey:['partai']});if(v)void context.refetch();};
 const restore=()=>{setParams(new URLSearchParams(location.search),{replace:true});setVerified(false);setVisible(false);qc.cancelQueries({queryKey:['partai']});qc.removeQueries({queryKey:['partai']});void context.refetch().then(()=>setVisible(true));};
 document.addEventListener('visibilitychange',check);window.addEventListener('pageshow',restore);
 return()=>{document.removeEventListener('visibilitychange',check);window.removeEventListener('pageshow',restore);};},[qc]);
 const previousScope=useRef(scope);
 useEffect(()=>{if(previousScope.current&&scope!==previousScope.current){qc.cancelQueries({queryKey:['partai']});qc.removeQueries({queryKey:['partai']});}previousScope.current=scope;},[scope,qc]);
 useEffect(()=>{document.documentElement.dataset.bsTheme=dark?'dark':'light';try{localStorage.setItem('pd.tema.timbang',dark?'dark':'light');}catch{}},[dark]);
 const feed=useInfiniteQuery({queryKey:['partai',scope,f.q,f.size,f.page,mobile],enabled:authorized,
  initialPageParam:f.page,queryFn:async({pageParam,signal})=>{const p=query(f,pageParam);p.delete('tab');const data=await read<Page>('partai?'+p,signal,scope);if(data.scope!==scope)throw new ApiError(409,'Sesi berubah. Muat ulang daftar.');return data;},
  getNextPageParam:(last)=>last.halaman*last.ukuran<last.total?last.halaman+1:undefined,
  retry:false,refetchOnWindowFocus:false,staleTime:0,gcTime:0});
 const pages=authorized?feed.data?.pages||[]:[];const first=pages[0];const last=pages.at(-1);const items=unique(pages);
 useEffect(()=>{if(first&&last&&(first.total!==last.total||first.partai!==last.partai||first.truk!==last.truk))setChanged(true);},[first,last]);
 // Canonical status changes offer refresh rather than moving a ticket under
 // the operator's finger. Context validation owns the single 15s heartbeat.
 const sentinel=useRef<HTMLDivElement>(null);const scrolled=useRef(false);
 useEffect(()=>{const scroll=()=>{scrolled.current=true;};window.addEventListener('scroll',scroll,{passive:true});return()=>window.removeEventListener('scroll',scroll);},[]);
 useEffect(()=>{if(!mobile||!sentinel.current||!authorized)return;const o=new IntersectionObserver(entries=>{if(entries[0]?.isIntersecting&&scrolled.current&&!changed&&feed.hasNextPage&&!feed.isFetching&&!feed.isError){void feed.fetchNextPage({cancelRefetch:false});}},{rootMargin:'180px'});o.observe(sentinel.current);return()=>o.disconnect();},[mobile,authorized,feed.hasNextPage,feed.isFetching,feed.isError,items.length,changed]);
 useEffect(()=>{if(!first)return;if(first.halaman!==f.page){setParams(query(f,first.halaman),{replace:true});return;}if(f.position){const el=document.getElementById('ticket-'+f.position);el?.scrollIntoView({block:'center'});el?.focus({preventScroll:true});}},[first?.halaman,first?.baris.length,f.position]);
 const {register,handleSubmit,reset,formState}=useForm<{q:string}>({defaultValues:{q:f.q}});
 useLayoutEffect(()=>reset({q:f.q}),[f.q,reset]);
 const change=(patch:Partial<Filters>)=>{scrolled.current=false;setChanged(false);setParams(query({...f,...patch,position:0}));};
 const refresh=()=>{setChanged(false);scrolled.current=false;if(f.page!==1){change({page:1});qc.removeQueries({queryKey:['partai']});}else void qc.resetQueries({queryKey:['partai',scope,f.q,f.size,f.page,mobile],exact:true});};
 const navigation=<Nav className="flex-column" aria-label="Navigasi utama">{context.data?.navigasi.map(n=><Nav.Link key={n.href} href={n.href} active={n.label==='Tiket Aktif'} aria-current={n.label==='Tiket Aktif'?'page':undefined}>{n.label}</Nav.Link>)}</Nav>;
 const authError=feed.error instanceof ApiError&&[401,403,409].includes(feed.error.status);
 const error=context.error||(authorized&&(!feed.data||authError)?feed.error:null);
 return <div className="app-shell">
  <aside className="desktop-nav"><span className="brand">TeraFlow</span>{navigation}<div className="account">{context.data?.nama}<small>{context.data?.peran}</small></div></aside>
  <header className="topbar"><button className="mobile-menu btn btn-outline-secondary" aria-label="Buka menu" onClick={()=>setMenu(true)}>☰</button><span>TeraFlow <span className="text-body-secondary">· Tiket Aktif</span></span><Button variant="outline-secondary" aria-label={dark?'Gunakan tema terang':'Gunakan tema gelap'} onClick={()=>setDark(!dark)}>{dark?'☀':'☾'}</Button></header>
  <Offcanvas show={menu} onHide={()=>setMenu(false)}><Offcanvas.Header closeButton><Offcanvas.Title>TeraFlow</Offcanvas.Title></Offcanvas.Header><Offcanvas.Body><Nav className="flex-column" aria-label="Menu ponsel">{context.data?.navigasi.filter(n=>n.label==='Pengaturan').map(n=><Nav.Link key={n.href} href={n.href}>{n.label}</Nav.Link>)}</Nav><p className="mt-4">{context.data?.nama}</p></Offcanvas.Body></Offcanvas>
  <main id="main"><h1>Tiket Aktif</h1><p className="text-body-secondary">Partai kecil · paling lama di atas · seluruh petugas</p>
   <Nav variant="underline" className="queue-tabs" aria-label="Jenis tiket aktif"><Nav.Link href="/timbangan/tiket?tab=truk">Truk{first?` (${last?.truk??first.truk})`:''}</Nav.Link><Nav.Link active aria-current="page" href="/timbangan/tiket?tab=partai">Partai kecil{first?` (${last?.partai??first.partai})`:''}</Nav.Link></Nav>
   <Form role="search" onSubmit={handleSubmit(v=>change({q:v.q.trim(),page:1}))} className="search-form"><Form.Group controlId="search"><Form.Label>Cari kode atau pihak</Form.Label><Form.Control type="search" maxLength={200} placeholder="Nama pihak atau kode tiket" {...register('q')}/></Form.Group><Button type="submit">Cari</Button>{f.q&&<Button variant="link" onClick={()=>change({q:'',page:1})}>Hapus filter</Button>}</Form>
   {changed&&<Alert variant="info"><span>Ada pembaruan tiket. </span><Button size="sm" onClick={refresh}>Muat ulang daftar</Button>{formState.isDirty&&<small className="d-block mt-2">Kata pencarian yang belum dikirim tetap tersimpan.</small>}</Alert>}
   {error?<Failure error={error} retry={()=>context.isError?void context.refetch():void feed.refetch()}/>:!first?<section className="loading" aria-busy="true"><Spinner size="sm"/><span>Memuat partai kecil…</span></section>:<>
    <p className="result-count" aria-live="polite">{last?.total??first.total} dari {last?.partai??first.partai} partai kecil{f.q?` untuk “${f.q}”`:''}</p>
    {!items.length?<section className="empty"><h2>{f.q?'Tidak ada tiket yang cocok':'Tidak ada partai yang terbuka'}</h2><p>{f.q?'Coba kata lain atau hapus filter.':'Tiket akan muncul setelah penimbangan dimulai.'}</p></section>:<div className="tickets" data-ticket-results data-page={first.halaman} data-size={first.ukuran} data-filter={first.filter.q}>{items.map(({ticket:t,page})=><a className="ticket" id={'ticket-'+t.id} key={t.id} href={detail(t,f,page)} onClick={e=>{if(e.button===0&&!e.metaKey&&!e.ctrlKey&&!e.shiftKey&&!e.altKey)rememberReturn(t,f,page);}}>
     <div className="ticket-head"><h2>{t.kode}</h2><span className="badge text-bg-light">Partai</span></div><p className="party">{t.pihak}</p><p className="text-body-secondary">{t.jenis} · {t.kegiatan}</p><div className="ticket-metrics"><span>{t.langkah} kali timbang</span><strong>{kg(t.berat_kg)} <small>sementara</small></strong></div><p className="ticket-time">Timbang pertama · {new Intl.DateTimeFormat('id-ID',{timeZone:context.data?.zona||'Asia/Jakarta',dateStyle:'medium',timeStyle:'short'}).format(new Date(t.waktu))}</p><div className="ticket-foot"><span>Belum ditutup</span><strong>Lanjutkan partai →</strong></div></a>)}</div>}
    {mobile&&feed.isFetchNextPageError&&<Failure error={feed.error!} retry={()=>void feed.fetchNextPage({cancelRefetch:false})}/>}
    <footer className="list-footer"><Form.Group controlId="size" className="size-picker"><Form.Label>Ditampilkan</Form.Label><Form.Select value={f.size} onChange={e=>change({size:Number(e.target.value) as Filters['size'],page:1})}>{[10,20,50,100].map(n=><option key={n} value={n}>{n}</option>)}</Form.Select></Form.Group>
     {mobile?<><span aria-live="polite">{items.length} tiket ditampilkan</span>{first.halaman>1&&<Button variant="link" onClick={()=>change({page:1})}>Lihat dari awal</Button>}</>:<nav aria-label="Halaman Partai kecil" className="page-controls"><Button variant="outline-primary" disabled={first.halaman<=1} onClick={()=>change({page:first.halaman-1})}>Sebelumnya</Button><span>Halaman {first.halaman} dari {Math.max(1,Math.ceil(first.total/first.ukuran))}</span><Button variant="outline-primary" disabled={first.halaman*first.ukuran>=first.total} onClick={()=>change({page:first.halaman+1})}>Berikutnya</Button></nav>}
    </footer><div ref={sentinel}/>{mobile&&feed.isFetchingNextPage&&<p role="status">Memuat tiket berikutnya…</p>}{mobile&&last&&!feed.hasNextPage&&items.length>0&&<p className="text-center text-body-secondary">Semua tiket yang cocok sudah ditampilkan.</p>}
   </>}
  </main>
  <nav className="bottom-nav" aria-label="Navigasi ponsel">{context.data?.navigasi.filter(n=>n.label!=='Pengaturan').map(n=><a key={n.href} href={n.href} aria-current={n.label==='Tiket Aktif'?'page':undefined}>{n.label}</a>)}</nav>
 </div>;
}
