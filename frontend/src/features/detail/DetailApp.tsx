import {CustomerReturnDetail} from './CustomerReturnDetail';
import {SupplierReturnDetail} from './SupplierReturnDetail';
import {LinkedPkDetail} from './LinkedPkDetail';
import {LinkedShippingDetail} from './LinkedShippingDetail';
import {useEffect,useRef,useState} from 'react';
import {useParams,useSearchParams} from 'react-router-dom';
import {useQuery,useQueryClient} from '@tanstack/react-query';
import {Alert,Button,Spinner,Table} from 'react-bootstrap';
import {TeraFlowShell} from '../../components/TeraFlowShell';
import {ApiError,kg,read,type Context} from '../../api/antrean';
import {readDetail,nativeAddress,isCustomerReturn,isSupplierReturn,isTransfer,isLinked,isLinkedPk,type Ticket} from '../../api/detail';
import {ShippingDetail} from './ShippingDetail';
import {TransferDetail} from './TransferDetail';
import {requiresNative} from '../antrean/legacyWork';

function Weight({value}:{value:string|null|undefined}){return <strong className="weight">{value==null?'Belum tersedia':kg(value)}</strong>;}
export function DetailApp(){
 const {id=''}=useParams();const [params]=useSearchParams();const back=params.get('kembali')||'/timbangan/transaksi';
 const qc=useQueryClient();const [visible,setVisible]=useState(document.visibilityState==='visible');const [verified,setVerified]=useState<string>();
 const context=useQuery({queryKey:['context'],queryFn:({signal})=>read<Context>('konteks',signal),retry:false,refetchInterval:visible?15000:false,refetchIntervalInBackground:false,refetchOnWindowFocus:'always',staleTime:0});
 const scope=context.data?.scope;
 const [shippingPanels,setShippingPanels]=useState<Record<string,boolean>>({});
 const shippingPosition=useRef<string|undefined>(undefined);
 useEffect(()=>{setShippingPanels({});},[scope,id]);
 useEffect(()=>{let current=true;if(context.isFetching||context.isError){setVerified(undefined);return;}
  if(context.data)void requiresNative(context.data.akun).then(needed=>{if(!current)return;if(needed){location.replace(nativeAddress());return;}setVerified(context.data!.scope);void qc.invalidateQueries({queryKey:['detail']});});
  return()=>{current=false;};
 },[context.dataUpdatedAt,context.isFetching,context.isError,qc]);
 const authorized=visible&&!!scope&&verified===scope&&!context.isError&&!context.isFetching;
 const detail=useQuery({queryKey:['detail',scope,id,back],enabled:authorized,queryFn:({signal})=>readDetail(id,back,signal,scope!),retry:false,gcTime:0,staleTime:0,refetchOnWindowFocus:false});
 useEffect(()=>{const hide=()=>{setVisible(document.visibilityState==='visible');setVerified(undefined);void qc.cancelQueries({queryKey:['detail']});qc.removeQueries({queryKey:['detail']});if(document.visibilityState==='visible')void context.refetch();};
  const restore=()=>{setVisible(true);setVerified(undefined);qc.removeQueries({queryKey:['detail']});void context.refetch();};
  document.addEventListener('visibilitychange',hide);window.addEventListener('pageshow',restore);return()=>{document.removeEventListener('visibilitychange',hide);window.removeEventListener('pageshow',restore);};
 },[qc]);
 const previous=useRef(scope);
 useEffect(()=>{if(previous.current&&previous.current!==scope){void qc.cancelQueries({queryKey:['detail']});qc.removeQueries({queryKey:['detail']});}previous.current=scope;},[scope,qc]);
 const data=authorized?detail.data:undefined;
 const main=useRef<HTMLElement>(null);const shippingHeight=useRef({key:'',height:0});
 useEffect(()=>{if(data?.ticket&&'pengiriman' in data.ticket&&main.current)shippingHeight.current={key:scope+':'+id,height:main.current.offsetHeight};},[data,shippingPanels,scope,id]);
 const title=useRef<HTMLHeadingElement>(null);const focused=useRef<string|undefined>(undefined);
 useEffect(()=>{if(data?.ticket&&focused.current!==String(data.ticket.id)){document.title=data.ticket.kode+' · TeraFlow';title.current?.focus({preventScroll:true});focused.current=String(data.ticket.id);}},[data]);
 useEffect(()=>{if(data?.state==='native')location.replace(data.native_href);},[data]);
 useEffect(()=>{if(context.data?.versi&&'serviceWorker' in navigator)void navigator.serviceWorker.register('/timbangan/sw.js?v='+encodeURIComponent(context.data.versi),{scope:'/timbangan/'}).catch(()=>{});},[context.data?.versi]);
 const inspectionFocus=useRef<string|undefined>(undefined);
 useEffect(()=>{if(data?.ticket?.pemeriksaan&&location.hash==='#pemeriksaan'&&inspectionFocus.current!==String(data.ticket.id)){const el=document.getElementById('pemeriksaan');el?.focus({preventScroll:true});el?.scrollIntoView();inspectionFocus.current=String(data.ticket.id);}},[data]);
 useEffect(()=>{const tab=params.get('tab');const key=scope+':'+id+':'+tab;if(data?.ticket&&('pengiriman' in data.ticket||'transfer' in data.ticket)&&tab&&['muatan','ringkasan','perhitungan','jejak'].includes(tab)&&shippingPosition.current!==key){shippingPosition.current=key;setShippingPanels(p=>({...p,[tab]:true}));requestAnimationFrame(()=>document.getElementById(('transfer' in data.ticket!?'transfer-':'shipping-')+tab)?.scrollIntoView());}},[data,params,scope,id]);
 const t=data?.ticket;const transfer=!!t&&'transfer' in t;const partai=t?.cara_timbang==='PARTAI';
 const readings=t?(partai?t.langkah:[{urutan:1,berat_kg:t.timbang1_kg,waktu:t.timbang1_waktu,catatan:null},...(t.timbang2_kg!==null?[{urutan:2,berat_kg:t.timbang2_kg,waktu:t.timbang2_waktu,catatan:null}]:[])]):[];
 const error=context.error||(authorized?detail.error:null);
 const session=error instanceof ApiError&&[401,403,409].includes(error.status);
 const backHref=data?.back_href||'/timbangan/transaksi';
 const originPath=backHref.split('?')[0];
 const activePath=transfer&&originPath==='/timbangan/'?'/timbangan/transaksi':originPath;
 const backLabel=originPath==='/timbangan/'?'Beranda':originPath==='/timbangan/tiket'?'Tiket Aktif':originPath==='/timbangan/laporan'?'Laporan & Pemeriksaan':'Riwayat Timbang';
 return <TeraFlowShell pageKind={transfer?'detail':undefined} context={authorized?context.data:undefined} activePath={activePath} title={transfer?'Detail tiket Transfer Internal':'Detail Tiket'} subtitle={t?.kode||'Rincian penimbangan'} wide backHref={backHref} backLabel={backLabel} breadcrumbItems={[{label:backLabel,href:backHref},{label:t?.kode||'Detail Tiket'}]}>
  <main ref={main} id="main" className={'tf-react-content detail-page'+(transfer?' isi':'')} style={!data?.ticket&&!error&&shippingHeight.current.key===scope+':'+id?{minHeight:shippingHeight.current.height}:undefined}><h1 ref={title} tabIndex={-1}>{transfer?'Detail riwayat timbang':'Detail Tiket'}</h1>
   {params.get('ok')&&<div className="pesan pesan--ok" role="status">{params.get('ok')}</div>}
   {params.get('err')&&<div className="pesan pesan--err" role="alert">{params.get('err')}</div>}
   {error?<Alert variant="warning" role="alert"><p>{error.message}</p>{session?<a href={'/timbangan/masuk?next='+encodeURIComponent(location.pathname+location.search)}>Periksa sesi</a>:<><Button onClick={()=>context.isError?void context.refetch():void detail.refetch()}>Coba lagi</Button><a className="btn btn-link" href={nativeAddress()}>Buka rincian lama</a></>}</Alert>:!t?<section className="loading" aria-busy="true"><Spinner size="sm"/> Memuat rincian tiket…</section>:<>
    {'incoming' in data&&data.incoming!=null&&<section className="detail-card" aria-label="Penerimaan PadiFlow"><h2>Penerimaan &amp; QC PadiFlow</h2><strong>{String((data.incoming as {label:string}).label)}</strong><p>{(data.incoming as {pesan?:string}).pesan}</p><p>Selesai timbang dan kontrol TeraFlow tidak menyatakan penerimaan atau QC selesai.</p><a href={data.native_href+'#rd-penerimaan'}>Lihat rincian penerimaan lengkap</a></section>}
    <div className="detail-controls"><div>{data.actions.map(a=><a className="btn btn-outline-primary" key={a.label} href={a.href}>{a.label}</a>)}</div></div>
    {isCustomerReturn(t)?<CustomerReturnDetail ticket={t} zone={context.data?.zona||'Asia/Jakarta'} panels={shippingPanels} onPanel={(key,open)=>setShippingPanels(p=>({...p,[key]:open}))} onRefresh={()=>void detail.refetch()} refreshing={detail.isFetching}/>:isSupplierReturn(t)?<SupplierReturnDetail ticket={t} zone={context.data?.zona||'Asia/Jakarta'} panels={shippingPanels} onPanel={(key,open)=>setShippingPanels(p=>({...p,[key]:open}))} onRefresh={()=>void detail.refetch()} refreshing={detail.isFetching}/>:isLinkedPk(t)?<LinkedPkDetail ticket={t} zone={context.data?.zona||'Asia/Jakarta'} panels={shippingPanels} onPanel={(key,open)=>setShippingPanels(p=>({...p,[key]:open}))} onRefresh={()=>void detail.refetch()} refreshing={detail.isFetching}/>:isLinked(t)?<LinkedShippingDetail ticket={t} onRefresh={()=>void detail.refetch()} refreshing={detail.isFetching}/>:isTransfer(t)?<TransferDetail ticket={t} zone={context.data?.zona||'Asia/Jakarta'} lockReason={data.lock_reason} panels={shippingPanels} onPanel={(key,open)=>setShippingPanels(p=>p[key]===open?p:{...p,[key]:open})}/>: 'pengiriman' in t?<ShippingDetail ticket={t} zone={context.data?.zona||'Asia/Jakarta'} onRefresh={()=>void detail.refetch()} refreshing={detail.isFetching} panels={shippingPanels} onPanel={(key,open)=>setShippingPanels(p=>p[key]===open?p:{...p,[key]:open})}/>:<>
    <section className="detail-card" data-detail-ticket={t.id}><div className="ticket-head"><h2>{t.kode}</h2><span className="badge text-bg-secondary">{t.status_transaksi==='VOID'?'Dibatalkan':t.status_tiket==='SELESAI'?'Selesai':t.status_tiket==='DITUTUP_PAKSA'?'Ditutup tanpa timbang kedua':'Masih berjalan'}</span></div><p className="party">{t.pihak}</p><p>{t.jenis} · {partai?'Partai kecil':t.cara_timbang==='SEKALI'?'Sekali timbang':'Dua kali timbang'}{t.jasa?' · Titipan jasa':''}</p>
     {t.void_alasan&&<Alert variant="warning">{t.void_alasan}</Alert>}{t.tutup_paksa_alasan&&<Alert variant="warning">{t.tutup_paksa_alasan}</Alert>}
     <div className="detail-metrics"><div><span>{t.status_tiket==='TERBUKA'?(partai?'Berat sementara':'Timbang pertama'):'Berat barang'}</span><Weight value={t.status_tiket==='TERBUKA'?t.timbang1_kg:t.berat_barang_kg}/></div><div><span>Penimbangan</span><strong>{readings.length} kali</strong></div><div><span>Koreksi tercatat</span><strong>{t.jumlah_revisi} kali</strong></div></div>
     {data.lock_reason&&<p className="text-body-secondary mb-0">{data.lock_reason}</p>}
    </section>
    {t.status_tiket==='SELESAI'&&<section className="detail-card"><h2>Perhitungan tersimpan</h2><dl className="detail-rows">{([['Berat bermuatan',t.berat_bermuatan_kg],['Berat kosong',t.berat_kosong_kg],['Netto timbangan',t.netto_timbangan_kg],['Total pengurang (termasuk tara lain)',t.total_tara_kg],['Tara lain',t.tara_lain_kg],['Berat barang',t.berat_barang_kg]] as [string,string|null][]).filter(([,v])=>v!==null).map(([label,v])=><div key={label}><dt>{label}</dt><dd><Weight value={v}/></dd></div>)}
     {t.status_kontrol&&t.status_kontrol!=='TANPA_KONTROL'&&<><div><dt>Menurut dokumen</dt><dd><Weight value={t.berat_acuan_kg}/></dd></div><div><dt>Selisih</dt><dd><Weight value={t.selisih_kg}/> · {t.selisih_persen==null?'—':Number(t.selisih_persen).toLocaleString('id-ID',{maximumFractionDigits:2})+'%'}</dd></div><div><dt>Status kontrol</dt><dd>{t.status_kontrol}</dd></div><div><dt>Batas wajar</dt><dd>{t.batas_bawah_kg===null?'Bebas':kg(t.batas_bawah_kg)} … {t.batas_atas_kg===null?'Bebas':kg(t.batas_atas_kg)}</dd></div></>}
    </dl>{t.keterangan&&<p>{t.keterangan}</p>}</section>}
    <section className="detail-card"><h2>Rincian penimbangan</h2><Table responsive className="detail-table"><thead><tr><th>Urutan & waktu</th><th className="text-end">Berat</th></tr></thead><tbody>{readings.map((p,i)=><tr key={i}><td>{p.urutan.toString().padStart(2,'0')} · {time(p.waktu,context.data?.zona)}{p.catatan&&<small className="d-block">{p.catatan}</small>}</td><td className="text-end"><Weight value={p.berat_kg}/></td></tr>)}</tbody></Table>{!readings.length&&<p>Belum ada rincian penimbangan.</p>}</section>
    <section className="detail-card"><h2>Keterangan</h2><dl className="detail-rows"><div><dt>Nomor polisi</dt><dd>{t.nomor_polisi||'—'}</dd></div><div><dt>Sopir</dt><dd>{t.nama_sopir||'—'}</dd></div>{partai&&<div><dt>Timbang pertama</dt><dd>{time(t.timbang1_waktu,context.data?.zona)}</dd></div>}{partai&&t.timbang2_kg!==null&&<div><dt>Timbang kedua</dt><dd><Weight value={t.timbang2_kg}/> · {time(t.timbang2_waktu,context.data?.zona)}</dd></div>}{t.status_tiket==='SELESAI'&&<div><dt>Jumlah karung</dt><dd>{t.jumlah_karung}</dd></div>}</dl>
     {t.muatan.map((m,i)=><div className="detail-cargo" key={i}><strong>{m.jenis_kode}</strong><p className="mb-0">{m.nomor_acuan||'Tanpa nomor dokumen'} · {m.jumlah_karung} karung · <Weight value={m.berat_acuan_kg}/></p><p className="mb-0">Tara per karung: <Weight value={m.tara_per_karung_kg}/></p>{m.catatan&&<p>{m.catatan}</p>}</div>)}{t.catatan&&<><h3>Catatan</h3><p className="preserve-lines">{t.catatan}</p></>}
    </section>
    {t.pemeriksaan&&<section className="detail-card" id="pemeriksaan" tabIndex={-1} aria-labelledby="pemeriksaan-judul" data-detail-pemeriksaan={t.pemeriksaan.id}>
     <h2 id="pemeriksaan-judul">Pemeriksaan selesai</h2>
     <dl className="detail-rows"><div><dt>Hasil pemeriksaan</dt><dd>{t.pemeriksaan.kategori_label}</dd></div><div><dt>Ditutup</dt><dd>{time(t.pemeriksaan.ditutup_pada,context.data?.zona)}</dd></div>{t.pemeriksaan.dilaporkan_ke&&<div><dt>Dilaporkan kepada</dt><dd>{t.pemeriksaan.dilaporkan_ke}</dd></div>}</dl>
     <p className="preserve-lines">{t.pemeriksaan.catatan_resolusi||'Catatan resolusi belum tercatat.'}</p>
     <p className="text-body-secondary">Temuan pemeriksaan tidak mengganti hasil timbang atau status kontrol yang tersimpan.</p>
     <a href={data.native_href+'#pemeriksaan'}>Lihat lembar pemeriksaan lama</a>
    </section>}
    {!!t.cetak.length&&<section className="detail-card"><h2>Riwayat cetak</h2><ul>{t.cetak.map((c,i)=><li key={i}>{c.urutan} · {c.format} · revisi {c.revisi} · {time(c.waktu,context.data?.zona)}{c.ulang?' · Cetak ulang':''}{c.alasan&&<span className="d-block">{c.alasan}</span>}</li>)}</ul></section>}
    </>}
   </>}
  </main>
 </TeraFlowShell>;
}
function time(v:string|null|undefined,zone='Asia/Jakarta'){if(!v)return '—';return new Intl.DateTimeFormat('id-ID',{timeZone:zone,dateStyle:'medium',timeStyle:'short'}).format(new Date(v));}
