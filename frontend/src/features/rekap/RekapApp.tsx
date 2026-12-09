import {useEffect,useLayoutEffect,useRef,useState} from 'react';
import {useSearchParams} from 'react-router-dom';
import {useInfiniteQuery,useQuery,useQueryClient} from '@tanstack/react-query';
import {useForm} from 'react-hook-form';
import {Alert,Button,Form,Nav,Offcanvas,Spinner} from 'react-bootstrap';
import {ApiError,kg} from '../../api/antrean';
import {filters,query,readReport,nativeAddress,unique,detail,type Context,type Report,type Page,type Filters} from '../../api/rekap';
import {requiresNative} from '../antrean/legacyWork';

function Failure({error,retry}:{error:Error;retry:()=>void}){
 const session=error instanceof ApiError&&[401,403,409].includes(error.status);
 return <Alert variant="warning" role="alert"><p>{error.message}</p>{session?<a href={'/timbangan/masuk?next='+encodeURIComponent(location.pathname+location.search)}>Periksa sesi</a>:<><Button onClick={retry}>Coba lagi</Button><a className="btn btn-link" href={nativeAddress()}>Buka laporan lama</a></>}</Alert>;
}
function useMobile(){const [v,set]=useState(()=>matchMedia('(max-width:767px)').matches);useEffect(()=>{const m=matchMedia('(max-width:767px)');const change=()=>set(m.matches);m.addEventListener('change',change);return()=>m.removeEventListener('change',change);},[]);return v;}
export function RekapApp(){
 const qc=useQueryClient(),[params,setParams]=useSearchParams(),mobile=useMobile();
 const [visible,setVisible]=useState(document.visibilityState==='visible'),[verified,setVerified]=useState<string>(),[menu,setMenu]=useState(false);
 const marker=useRef<string|null>(null),[updated,setUpdated]=useState(false),[disconnected,setDisconnected]=useState(false);
 const [dark,setDark]=useState(()=>{try{return localStorage.getItem('pd.tema.timbang')==='dark';}catch{return false;}});
 const context=useQuery({queryKey:['rekap-context'],queryFn:({signal})=>readReport<Context>('/konteks',signal),retry:false,refetchInterval:visible?15000:false,refetchIntervalInBackground:false,refetchOnWindowFocus:'always',staleTime:0});
 const scope=context.data?.scope,f=filters(params,context.data?.defaults||{dari:'',sampai:''});
 useEffect(()=>{let current=true;const abort=new AbortController();if(context.isFetching||context.isError){setVerified(undefined);return;}
  if(context.data)void requiresNative(context.data.akun).then(async needed=>{if(!current)return;if(needed){location.replace(nativeAddress());return;}
   try{const r=await fetch('/timbangan/keadaan',{credentials:'same-origin',cache:'no-store',redirect:'error',signal:abort.signal});if(!r.ok)throw new Error();const j=await r.json();if(typeof j.n!=='string')throw new Error();if(!current)return;if(marker.current!==null&&marker.current!==j.n)setUpdated(true);marker.current=j.n;}catch{if(current)setDisconnected(true);}
   if(current)setVerified(context.data!.scope);});
  return()=>{current=false;abort.abort();};},[context.isFetching,context.isError,context.dataUpdatedAt]);
 const authorized=visible&&!!scope&&verified===scope&&!context.isFetching&&!context.isError;
 const clear=()=>{void qc.cancelQueries({queryKey:['rekap-data']});qc.removeQueries({queryKey:['rekap-data']});};
 useEffect(()=>{const hide=()=>{setVisible(document.visibilityState==='visible');setVerified(undefined);clear();if(document.visibilityState==='visible')void context.refetch();};
  const restore=()=>{setParams(new URLSearchParams(location.search),{replace:true});setVisible(true);setVerified(undefined);clear();void context.refetch();};
  document.addEventListener('visibilitychange',hide);window.addEventListener('pageshow',restore);return()=>{document.removeEventListener('visibilitychange',hide);window.removeEventListener('pageshow',restore);};},[qc]);
 const previous=useRef(scope);useEffect(()=>{if(previous.current&&previous.current!==scope){clear();marker.current=null;setUpdated(false);}previous.current=scope;},[scope,qc]);
 useEffect(()=>{if(!authorized||typeof EventSource==='undefined')return;const es=new EventSource('/timbangan/aliran');es.onmessage=event=>{try{const j=JSON.parse(event.data);if(typeof j.n!=='string')throw new Error();if(marker.current===null||marker.current!==j.n)setUpdated(true);setDisconnected(false);}catch{setDisconnected(true);}};es.onerror=()=>setDisconnected(true);return()=>es.close();},[authorized,scope]);
 useEffect(()=>{document.documentElement.dataset.bsTheme=dark?'dark':'light';try{localStorage.setItem('pd.tema.timbang',dark?'dark':'light');}catch{}},[dark]);
 useEffect(()=>{if(context.data?.versi&&'serviceWorker' in navigator)void navigator.serviceWorker.register('/timbangan/sw.js?v='+encodeURIComponent(context.data.versi),{scope:'/timbangan/'}).catch(()=>{});},[context.data?.versi]);
 const report=useQuery({queryKey:['rekap-data','summary',scope,f.dari,f.sampai],enabled:authorized,queryFn:({signal})=>readReport<Report>('?'+new URLSearchParams({dari:f.dari,sampai:f.sampai}),signal,scope),retry:false,staleTime:0,gcTime:0,refetchOnWindowFocus:false});
 const feed=useInfiniteQuery({queryKey:['rekap-data','list',scope,f.dari,f.sampai,f.page,f.size,mobile],enabled:authorized,initialPageParam:f.page,
  queryFn:({pageParam,signal})=>readReport<Page>('/selisih?'+query(f,pageParam),signal,scope),getNextPageParam:p=>p.halaman*p.ukuran<p.total?p.halaman+1:undefined,retry:false,staleTime:0,gcTime:0,refetchOnWindowFocus:false});
 const sessionError=[report.error,feed.error].find(e=>e instanceof ApiError&&[401,403,409].includes(e.status));
 const data=authorized&&!sessionError?report.data:undefined,pages=authorized&&!sessionError?feed.data?.pages||[]:[],first=pages[0],last=pages.at(-1),items=unique(pages);
 const changed=updated||!!(data&&first&&(data.ringkasan.perlu_periksa!==first.total||(last&&last.total!==first.total)));
 const [datesOpen,setDatesOpen]=useState(false),[guide,setGuide]=useState(false);
 const {register,handleSubmit,reset}=useForm<{dari:string;sampai:string}>({defaultValues:{dari:f.dari,sampai:f.sampai}});
 useLayoutEffect(()=>reset({dari:f.dari,sampai:f.sampai}),[f.dari,f.sampai,reset]);
 const scrolled=useRef(false),sentinel=useRef<HTMLDivElement>(null);
 useEffect(()=>{const scroll=()=>{scrolled.current=true;};window.addEventListener('scroll',scroll,{passive:true});return()=>window.removeEventListener('scroll',scroll);},[]);
 useEffect(()=>{if(!mobile||!sentinel.current||!authorized)return;const o=new IntersectionObserver(e=>{if(e[0]?.isIntersecting&&scrolled.current&&!changed&&feed.hasNextPage&&!feed.isFetching&&!feed.isError)void feed.fetchNextPage({cancelRefetch:false});},{rootMargin:'180px'});o.observe(sentinel.current);return()=>o.disconnect();},[mobile,authorized,changed,feed.hasNextPage,feed.isFetching,feed.isError,items.length]);
 const change=(patch:Partial<Filters>)=>{scrolled.current=false;setParams(query({...f,...patch,position:0}));};
 useEffect(()=>{if(data&&(data.filter.dari!==f.dari||data.filter.sampai!==f.sampai))setParams(query({...f,...data.filter}),{replace:true});},[data?.filter.dari,data?.filter.sampai,f.dari,f.sampai]);
 useEffect(()=>{if(!first)return;if(first.halaman!==f.page){setParams(query(f,first.halaman),{replace:true});return;}if(f.position){const el=document.getElementById('report-ticket-'+f.position);el?.scrollIntoView({block:'center'});el?.focus({preventScroll:true});}},[first?.halaman,first?.baris.length,f.position]);
 const refresh=()=>{clear();marker.current=null;setUpdated(false);setDisconnected(false);setVerified(undefined);void context.refetch();};
 const nav=context.data?.navigasi||[],active='/timbangan/laporan',error=context.error||sessionError;
 const period=new URLSearchParams({dari:data?.filter.dari||f.dari,sampai:data?.filter.sampai||f.sampai});
 const tab=(t:string)=>'/timbangan/laporan?'+new URLSearchParams({...Object.fromEntries(period),tab:t});
 const navigation=<Nav className="flex-column" aria-label="Navigasi utama">{nav.map(n=><Nav.Link key={n.href} href={n.href} active={n.href===active} aria-current={n.href===active?'page':undefined}>{n.label}</Nav.Link>)}</Nav>;
 return <div className="app-shell">
  <aside className="desktop-nav"><span className="brand">TeraFlow</span>{navigation}<div className="account">{context.data?.nama}<small>{context.data?.peran}</small></div></aside>
  <header className="topbar"><Button className="mobile-menu" variant="outline-secondary" aria-label="Buka menu" onClick={()=>setMenu(true)}>☰</Button><span>TeraFlow · Rekap</span><Button variant="outline-secondary" aria-label={dark?'Gunakan tema terang':'Gunakan tema gelap'} onClick={()=>setDark(!dark)}>{dark?'☀':'☾'}</Button></header>
  <Offcanvas show={menu} onHide={()=>setMenu(false)}><Offcanvas.Header closeButton><Offcanvas.Title>TeraFlow</Offcanvas.Title></Offcanvas.Header><Offcanvas.Body>{navigation}</Offcanvas.Body></Offcanvas>
  <main id="main" className="rekap-page"><div className="ticket-head"><div><h1>Laporan &amp; Pemeriksaan</h1><p>Rekap timbang dan penelusuran selisih</p></div><Button variant="outline-secondary" onClick={()=>setGuide(!guide)} aria-expanded={guide}>Panduan</Button></div>
   <Nav variant="underline" className="queue-tabs" aria-label="Bagian laporan"><Nav.Link active aria-current="page" href={tab('rekap')}>Rekap</Nav.Link><Nav.Link href={tab('pemeriksaan')}>Pemeriksaan{data?' ('+data.ringkasan.jumlah_pemeriksaan_terbuka+' terbuka)':''}</Nav.Link><Nav.Link href={tab('pemantauan')}>Pemantauan pihak</Nav.Link></Nav>
   {guide&&<section className="detail-card"><h2>Panduan Rekap</h2><p>Aktivitas dan daftar selisih mengikuti periode. Pemeriksaan terbuka mencakup semua tanggal. Mengoreksi angka tidak otomatis menutup lembar pemeriksaan.</p><p>Masuk termasuk retur masuk; keluar termasuk retur keluar. Transfer internal dan jasa timbang tidak masuk kedua total berat. CSV mengikuti periode, tanpa tiket dibatalkan; tab dan ukuran daftar tidak membatasi CSV.</p><Button variant="link" onClick={()=>setGuide(false)}>Tutup panduan</Button></section>}
   {error?<Failure error={error} retry={()=>void context.refetch()}/>:!context.data?<section className="loading" aria-busy="true"><Spinner size="sm"/> Memuat konteks laporan…</section>:<>
    <section className="detail-card"><Button variant="link" className="p-0" aria-expanded={datesOpen} onClick={()=>setDatesOpen(!datesOpen)}>Periode {dateText(f.dari)} – {dateText(f.sampai)} · Filter periode</Button>
     {datesOpen&&<Form className="rekap-filters mt-3" onSubmit={handleSubmit(v=>change({...v,page:1}))}><Form.Group controlId="report-from"><Form.Label>Dari</Form.Label><Form.Control type="date" {...register('dari')}/></Form.Group><Form.Group controlId="report-to"><Form.Label>Sampai</Form.Label><Form.Control type="date" {...register('sampai')}/></Form.Group><Button type="submit">Terapkan periode</Button></Form>}
    </section>
    {report.error?<Failure error={report.error} retry={()=>void report.refetch()}/>:!data?<section className="loading" aria-busy="true"><Spinner size="sm"/> Memuat ringkasan…</section>:<>
     <section className="detail-card" aria-label="Tindak lanjut semua tanggal"><h2>Perlu ditindaklanjuti · semua tanggal</h2>{data.ringkasan.jumlah_pemeriksaan_terbuka?<><p><strong>{data.ringkasan.jumlah_pemeriksaan_terbuka} lembar pemeriksaan masih terbuka</strong></p><p>Termasuk angka yang sudah dikoreksi. Mengoreksi angkanya tidak menutup lembarnya.</p><a className="btn btn-primary" href={tab('pemeriksaan')}>Buka pemeriksaan</a></>:<p>Semua pemeriksaan sudah ditutup. Riwayat selisih dan hasil pemeriksaan tetap tersedia.</p>}</section>
     <section className="detail-card" aria-label="Aktivitas periode terpilih"><h2>Aktivitas periode terpilih</h2><p>{dateText(data.filter.dari)} – {dateText(data.filter.sampai)}</p><div className="detail-metrics">{([['Transaksi',data.ringkasan.jumlah],['Tiket terbuka',data.ringkasan.tiket_terbuka],['Di luar batas',data.ringkasan.perlu_periksa]] as const).map(([label,value])=><div key={label}><span>{label}</span><strong>{value.toLocaleString('id-ID')}</strong></div>)}</div><dl className="detail-rows"><div><dt>Barang masuk</dt><dd><strong>{kg(data.ringkasan.masuk_kg)}</strong></dd></div><div><dt>Barang keluar</dt><dd><strong>{kg(data.ringkasan.keluar_kg)}</strong></dd></div></dl><p className="text-body-secondary mb-0">Masuk termasuk retur masuk; keluar termasuk retur keluar. Transfer internal dan jasa timbang tidak masuk kedua total berat.</p></section>
    </>}
    {changed&&<Alert variant="info">Ada pembaruan data sejak ringkasan dibaca. <Button size="sm" onClick={refresh}>Muat ulang laporan</Button></Alert>}
    {disconnected&&<Alert variant="warning">Sambungan pembaruan belum tersedia. Angka belum dikonfirmasi ulang. <Button size="sm" onClick={refresh}>Periksa pembaruan</Button></Alert>}
    <section className="detail-card"><h2>Selisih di luar batas</h2><p className="text-body-secondary">Sesuai periode · status kontrol tetap tercatat meski pemeriksaannya selesai.</p>
     {feed.error&&!feed.data?<Failure error={feed.error} retry={()=>void feed.refetch()}/>:!first?<p role="status">Memuat daftar selisih…</p>:<><p aria-live="polite">{last?.total??first.total} transaksi · terbaru dahulu</p>
      {!items.length?<p>Tidak ada selisih di luar batas pada periode ini.</p>:<div className="rekap-records">{items.map(({row:r,page})=><article className="detail-card" id={'report-ticket-'+r.id} tabIndex={-1} key={r.id}><div className="ticket-head"><h3>{r.kode}</h3><span className="badge text-bg-warning">Kontrol: {r.status_label}</span></div><p className="party">{r.pihak}</p><p>{dateText(r.tanggal)} · {r.nomor_polisi||'Tanpa kendaraan'} · {r.jenis}</p><div className="ticket-head"><strong>Selisih {r.selisih_kg===null?'belum tersedia':kg(r.selisih_kg)}</strong><span>{r.pemeriksaan?'Pemeriksaan '+(r.pemeriksaan==='SELESAI'?'selesai':'terbuka'):'Tanpa lembar pemeriksaan'}</span></div><a href={detail(r,f,page)} onClick={e=>{if(e.button===0&&!e.metaKey&&!e.ctrlKey&&!e.shiftKey&&!e.altKey){const q=query(f,page);q.set('posisi',String(r.id));history.replaceState(history.state,'','/timbangan/laporan?'+q);}}}>Lihat rincian</a></article>)}</div>}
      {feed.isFetchNextPageError&&<Failure error={feed.error!} retry={()=>void feed.fetchNextPage({cancelRefetch:false})}/>}
      <footer className="list-footer"><Form.Group controlId="report-size" className="size-picker"><Form.Label>Ditampilkan</Form.Label><Form.Select value={f.size} onChange={e=>change({size:Number(e.target.value) as Filters['size'],page:1})}>{[10,20,50,100].map(n=><option key={n} value={n}>{n}</option>)}</Form.Select></Form.Group>{mobile?<span>{items.length} transaksi ditampilkan{first.halaman>1&&<Button variant="link" onClick={()=>change({page:1})}>Lihat dari awal</Button>}</span>:<nav className="page-controls" aria-label="Halaman selisih"><Button variant="outline-primary" disabled={first.halaman<=1} onClick={()=>change({page:first.halaman-1})}>Sebelumnya</Button><span>Halaman {first.halaman} dari {Math.max(1,Math.ceil(first.total/first.ukuran))}</span><Button variant="outline-primary" disabled={first.halaman*first.ukuran>=first.total} onClick={()=>change({page:first.halaman+1})}>Berikutnya</Button></nav>}</footer><div ref={sentinel}/>{feed.isFetchingNextPage&&<p role="status">Memuat transaksi berikutnya…</p>}
     </>}
    </section>
    {authorized&&<section><a className="btn btn-outline-primary" href={'/timbangan/ekspor.csv?'+period} target="_blank" rel="noopener" download>Unduh CSV</a><p className="text-body-secondary mt-2">CSV mengikuti periode, tanpa tiket dibatalkan. Ukuran daftar dan tab tidak membatasi ekspor.</p></section>}
   </>}
  </main><nav className="bottom-nav" aria-label="Navigasi ponsel">{nav.filter(n=>n.label!=='Pengaturan').map(n=><a key={n.href} href={n.href} aria-current={n.href===active?'page':undefined}>{n.label}</a>)}</nav>
 </div>;
}
function dateText(v:string){if(!/^\d{4}-\d{2}-\d{2}$/.test(v))return v||'…';const [y,m,d]=v.split('-').map(Number);const stamp=new Date(0);stamp.setUTCFullYear(y,m-1,d);return new Intl.DateTimeFormat('id-ID',{dateStyle:'medium',timeZone:'UTC'}).format(stamp);}
