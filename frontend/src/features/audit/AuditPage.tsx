import {useEffect,useRef,useState,type FormEvent,type MouseEvent} from 'react';
import {useSearchParams} from 'react-router-dom';
import {useInfiniteQuery} from '@tanstack/react-query';
import {readAudit,type AuditPageData} from '../../api/audit';
import {ApiError} from '../../api/antrean';
import {TeraFlowShell} from '../../components/TeraFlowShell';
import {canonical,checkAppend,filters,last,params,positive,preferenceKey,size,sizes} from './paging';
import './audit.css';
type Row=AuditPageData['baris'][number];
const denied=(e:unknown)=>e instanceof ApiError&&[401,403,409].includes(e.status);
function Details({row}:{row:Row}){
 return row.sebelum.length||row.sesudah.length?<details><summary>{row.ringkasan||'Lihat rincian'}</summary><div className="audit-changes">{[['Sebelum',row.sebelum],['Sesudah',row.sesudah]].map(([title,raw])=>{const pairs=raw as Row['sebelum'];return pairs.length?<section key={title as string} aria-label={title as string}><div className="lbl">{title as string}</div>{pairs.map((p,i)=><div className="baris" key={i}><span>{p.label}</span><b>{p.nilai}</b></div>)}</section>:null;})}{(row.perangkat||row.ip)&&<div className="bantu">{row.perangkat||'tanpa kode perangkat'}{row.ip&&' · '+row.ip}</div>}</div></details>:row.ringkasan?<>{row.ringkasan}{row.perangkat&&<span className="bantu"> · {row.perangkat}</span>}</>:<span className="bantu">{row.perangkat||'—'}</span>;
}
function Actor({row}:{row:Row}){return <>{row.oleh}{row.penanda&&<> <span className={'lencana lencana--'+(row.penanda==='sistem'?'hati':'netral')}>{row.penanda}</span></>}</>;}
function AuditFilters({q,data,metadata,limit,restricted,submit}:{q:URLSearchParams;data:AuditPageData|undefined;metadata:AuditPageData|undefined;limit:number;restricted:boolean;submit:(e:FormEvent<HTMLFormElement>)=>void}){
 const dirty=useRef(new Set<string>()),[values,setValues]=useState(()=>Object.fromEntries(filters.map(k=>[k,last(q,k)])) as AuditPageData['filter']);
 useEffect(()=>{if(data)setValues(old=>Object.fromEntries(filters.map(k=>[k,dirty.current.has(k)?old[k]:data.filter[k]])) as AuditPageData['filter']);},[data?.filter]);
 const input=(key:typeof filters[number])=>({value:values[key],onChange:(e:{target:{value:string}})=>{dirty.current.add(key);setValues(v=>({...v,[key]:e.target.value}));}});
 return <form method="get" action="/timbangan/audit" className="kartu saring" onSubmit={submit}>
    <input type="hidden" name="per_halaman" value={limit}/>
    <div className="grup"><label className="lbl" htmlFor="audit-dari">Dari</label><input className="fld" id="audit-dari" type="date" name="dari" {...input('dari')}/></div>
    <div className="grup"><label className="lbl" htmlFor="audit-sampai">Sampai</label><input className="fld" id="audit-sampai" type="date" name="sampai" {...input('sampai')}/></div>
    <div className="grup"><label className="lbl" htmlFor="audit-aksi">Aksi</label><select className="fld" id="audit-aksi" name="aksi" {...input('aksi')}><option value="">Semua</option>{[...new Set([...(metadata?.aksi_ada||[]),values.aksi].filter(Boolean))].map(a=><option key={a} value={a}>{a}</option>)}</select></div>
    <div className="grup"><label className="lbl" htmlFor="audit-oleh">Oleh</label><select className="fld" id="audit-oleh" name="oleh" {...input('oleh')}><option value="">Siapa saja</option>{metadata?.orang.map(o=><option key={o.id} value={o.id}>{o.nama}</option>)}</select></div>
    <div className="grup lebar-penuh"><label className="lbl" htmlFor="audit-cari">Cari</label><input className="fld teks" id="audit-cari" name="cari" {...input('cari')} placeholder="Nomor transaksi, nama, isi ringkasan"/></div>
    <button type="submit" className="tbl lebar-penuh" disabled={restricted}>Terapkan</button>
   </form>;
}
function useMobile(){const [mobile,set]=useState(()=>typeof matchMedia==='function'&&matchMedia('(max-width:1199px)').matches);useEffect(()=>{if(typeof matchMedia!=='function')return;const m=matchMedia('(max-width:1199px)'),change=()=>set(m.matches);m.addEventListener('change',change);return()=>m.removeEventListener('change',change);},[]);return mobile;}
export function AuditPage(){
 const [search,setSearch]=useSearchParams(),bound=document.getElementById('root')?.dataset.auditScope;
 const remembered=useRef<string|undefined>(bound),meta=useRef<AuditPageData|undefined>(undefined),snapshot=useRef<{key:string;pages:AuditPageData[]}>({key:'',pages:[]}),sentinel=useRef<HTMLDivElement>(null),scrolled=useRef(false),requestMore=useRef(()=>{});
 const mobile=useMobile(),[visible,setVisible]=useState(document.visibilityState==='visible'),[epoch,setEpoch]=useState(0);
 const q=params(search.toString(),bound),requested=positive(last(q,'hal')),limit=size(last(q,'per_halaman')),key=q.toString()+'|'+mobile+'|'+epoch;
 const feed=useInfiniteQuery({queryKey:['audit',key],initialPageParam:requested,enabled:visible,retry:false,gcTime:0,staleTime:Infinity,refetchOnWindowFocus:false,refetchOnReconnect:false,
  queryFn:async({pageParam,signal})=>{const p=new URLSearchParams(q);p.set('hal',String(pageParam));const value=await readAudit('?'+p,signal,remembered.current);signal.throwIfAborted();
   if(value.per_halaman!==limit)throw new ApiError(503,'Ukuran jejak audit tidak sesuai.');
   if(snapshot.current.key!==key)snapshot.current={key,pages:[]};const previous=snapshot.current.pages;
   if(pageParam!==requested){if(!previous.length)throw new ApiError(409,'Daftar berubah. Muat ulang jejak audit.');checkAppend(previous[0],previous.at(-1)!,value,new Set(previous.flatMap(p=>p.baris.map(r=>r.id))));snapshot.current.pages=[...previous,value];}else snapshot.current.pages=[value];
   remembered.current??=value.scope;meta.current=value;return value;},
  getNextPageParam:p=>p.berikutnya?p.halaman+1:undefined});
 const restricted=denied(feed.error),pages=visible&&!restricted&&(!feed.isRefetching||feed.isFetchingNextPage)?feed.data?.pages||[]:[],data=pages[0],end=pages.at(-1),metadata=restricted?undefined:data||meta.current,rows=pages.flatMap(p=>p.baris);
 const error=feed.error&&(!data||restricted)?feed.error:null;
 const fallback=new URLSearchParams(q);fallback.set('mode','native');
 const change=(patch:Record<string,string>)=>{scrolled.current=false;const next=data?canonical(data):new URLSearchParams(q);for(const [k,v]of Object.entries(patch)){if(v)next.set(k,v);else next.delete(k);}next.delete('posisi');setSearch(next);};
 const retry=()=>{scrolled.current=false;snapshot.current={key:'',pages:[]};setEpoch(n=>n+1);};
 const more=()=>{if(mobile&&feed.hasNextPage&&!feed.isFetching&&!restricted)void feed.fetchNextPage({cancelRefetch:false});};requestMore.current=more;
 useEffect(()=>{scrolled.current=false;},[key]);
 useEffect(()=>{const restore=()=>{const v=document.visibilityState==='visible';setVisible(v);meta.current=undefined;snapshot.current={key:'',pages:[]};scrolled.current=false;setSearch(new URLSearchParams(location.search),{replace:true});setEpoch(n=>n+1);};document.addEventListener('visibilitychange',restore);window.addEventListener('pageshow',restore);return()=>{document.removeEventListener('visibilitychange',restore);window.removeEventListener('pageshow',restore);};},[setSearch]);
 useEffect(()=>{const intent=()=>{scrolled.current=true;const r=sentinel.current?.getBoundingClientRect();if(mobile&&r&&r.top<=innerHeight+120&&r.bottom>=0)requestMore.current();},keyboard=(e:KeyboardEvent)=>{if(['PageDown','ArrowDown','End',' '].includes(e.key))intent();};window.addEventListener('wheel',intent,{passive:true});window.addEventListener('touchmove',intent,{passive:true});window.addEventListener('keydown',keyboard);return()=>{window.removeEventListener('wheel',intent);window.removeEventListener('touchmove',intent);window.removeEventListener('keydown',keyboard);};},[mobile]);
 useEffect(()=>{if(!mobile||!visible||!sentinel.current||!data||typeof IntersectionObserver==='undefined')return;const observer=new IntersectionObserver(entries=>{if(entries.some(e=>e.isIntersecting)&&scrolled.current&&!feed.isError)more();},{rootMargin:'120px 0px'});observer.observe(sentinel.current);return()=>observer.disconnect();},[mobile,visible,key,data,rows.length,feed.hasNextPage,feed.isFetching,feed.isError]);
 useEffect(()=>{if(!data)return;const normalized=canonical(data);const position=last(search,'posisi');if(position)normalized.set('posisi',position);history.replaceState(history.state,'','/timbangan/audit?'+normalized);try{localStorage.setItem(preferenceKey(data.scope),String(data.per_halaman));}catch{}
  if(position)document.getElementById('audit-'+position)?.scrollIntoView({block:'center'});
 },[data]);
 useEffect(()=>{if(!mobile||pages.length<2||!end?.baris.length)return;const p=canonical(end);p.set('posisi',String(end.baris[0].id));history.replaceState(history.state,'','/timbangan/audit?'+p);},[mobile,end]);
 const submit=(e:FormEvent<HTMLFormElement>)=>{e.preventDefault();const f=new FormData(e.currentTarget);change({...Object.fromEntries(filters.map(k=>[k,String(f.get(k)||'')])),hal:'1',per_halaman:String(limit)});};
 const link=(e:MouseEvent<HTMLAnchorElement>,url:string)=>{if(e.button||e.metaKey||e.ctrlKey||e.shiftKey||e.altKey)return;e.preventDefault();scrolled.current=false;setSearch(new URL(url,location.href).searchParams);};
 return <TeraFlowShell context={metadata} loading={visible&&!error&&!metadata} activePath="/timbangan/pengaturan" title="Jejak audit" subtitle={data?data.total+' baris':''} wide backHref="/timbangan/pengaturan?bagian=pengguna" breadcrumbItems={[{label:'Beranda',href:'/timbangan/'},{label:'Pengaturan',href:'/timbangan/pengaturan'},{label:'Jejak audit'}]}>
  <main className="isi audit-list" data-jejak-audit>
   <AuditFilters key={q.toString()} q={q} data={data} metadata={metadata} limit={limit} restricted={restricted} submit={submit}/>
   <div className="bantu audit-note">Jejak audit hanya bertambah — tidak ada baris yang bisa diubah atau dihapus dari sini, termasuk oleh Anda. Untuk akun yang sudah dihapus, namanya tetap terbaca karena disalin ke barisnya sejak baris itu ditulis.</div>
   {error?<div className="pesan pesan--err" role="alert"><p>{error.message}</p>{restricted?<a href={'/timbangan/masuk?next='+encodeURIComponent('/timbangan/audit?'+q)}>Periksa sesi</a>:<><button className="tbl" onClick={retry}>Coba lagi</button> <a href={'/timbangan/audit?'+fallback}>Buka jejak audit lama</a></>}</div>:!data?<p role="status">Memuat jejak audit…</p>:!rows.length?<div className="kartu">Tidak ada jejak pada rentang dan saringan ini.</div>:mobile?<div className="audit-cards" role="list" aria-label="Jejak audit">{rows.map(row=><article className="kartu audit-card" role="listitem" key={row.id} id={'audit-'+row.id} data-audit-id={row.id}><header><time>{row.waktu}</time><span className={'lencana lencana--'+row.nada}>{row.aksi}</span></header><dl><div><dt>Oleh</dt><dd data-audit-actor><Actor row={row}/></dd></div><div><dt>Objek</dt><dd>{row.objek}</dd></div></dl><Details row={row}/></article>)}</div>:<div className="kartu audit-table"><div className="gulung"><table><thead><tr><th>Waktu</th><th>Oleh</th><th>Aksi</th><th>Objek</th><th>Rincian</th></tr></thead><tbody>{rows.map(row=><tr key={row.id} id={'audit-'+row.id} data-audit-id={row.id}><td>{row.waktu}</td><td data-audit-actor><Actor row={row}/></td><td><span className={'lencana lencana--'+row.nada}>{row.aksi}</span></td><td>{row.objek}</td><td className="audit-details"><Details row={row}/></td></tr>)}</tbody></table></div></div>}
   <nav className="audit-pagination" aria-label="Halaman jejak audit">
    <span aria-live="polite">{data?data.total?`${(data.halaman-1)*limit+1}–${Math.min((end?.halaman||data.halaman)*limit,data.total)} dari ${data.total} data`:'0 data':error?'Jumlah belum tersedia':'Memuat jumlah…'}</span>
    <form method="get" action="/timbangan/audit" onSubmit={e=>e.preventDefault()}><label htmlFor="audit-size">Tampilkan</label><select className="fld" id="audit-size" name="per_halaman" aria-label="Jumlah data per halaman" value={limit} disabled={restricted} onChange={e=>change({per_halaman:e.target.value,hal:'1'})}>{sizes.map(n=><option key={n} value={n}>{n}</option>)}</select><span>{mobile?'kartu per muat':'per halaman'}</span></form>
    {!mobile&&<div className="audit-page-actions">{data?.sebelumnya?<a className="tbl halus" href={data.sebelumnya} onClick={e=>link(e,data.sebelumnya!)}>Sebelumnya</a>:<button className="tbl halus" disabled>Sebelumnya</button>}<span>{data?`Hal. ${data.halaman}/${Math.max(1,Math.ceil(data.total/limit))}`:'Halaman belum tersedia'}</span>{data?.berikutnya?<a className="tbl halus" href={data.berikutnya} onClick={e=>link(e,data.berikutnya!)}>Berikutnya</a>:<button className="tbl halus" disabled>Berikutnya</button>}</div>}
   </nav>
   {mobile&&data&&<div className="audit-more" ref={sentinel}><p role="status">{feed.isFetchingNextPage?'Memuat kartu berikutnya…':!feed.hasNextPage?'Semua hasil filter sudah ditampilkan.':'Gulir untuk memuat kartu berikutnya.'}</p>{feed.isFetchNextPageError&&!restricted&&<p role="alert">{feed.error!.message}</p>}{feed.hasNextPage&&<button className="tbl halus" type="button" disabled={feed.isFetching} onClick={more}>{feed.isFetchNextPageError?'Coba lagi':'Muat lagi'}</button>}</div>}
  </main>
 </TeraFlowShell>;
}
