import {useParams} from 'react-router-dom';
import {useEffect,useRef,useState} from 'react';
import {ApiError,read,type Context} from '../../api/antrean';
import {readJasa,type Inbound} from '../../api/jasa-masuk';
function nativeShippingAddress(){const u=new URL(location.href);u.searchParams.set('mode','native');return u.pathname+u.search+u.hash;}
import {TeraFlowShell} from '../../components/TeraFlowShell';
import {FirstForm} from '../penimbangan/FirstForm';
export function JasaPage(){
 const {kind:raw=''}=useParams(),kind=raw.toUpperCase(),[data,setData]=useState<Inbound>(),[error,setError]=useState<Error>(),[denied,setDenied]=useState(false),[attempt,setAttempt]=useState(0),initial=useRef(location.pathname);
 useEffect(()=>{if(location.pathname!==initial.current){location.assign(location.href);return;}const abort=new AbortController();void readJasa(kind,abort.signal).then(d=>{if(!abort.signal.aborted){setData(d);document.title='Timbang 1 · '+d.formulir!.nama+' · JASA · TeraFlow';}}).catch(e=>{if(!abort.signal.aborted)setError(e);});return()=>abort.abort();},[kind,attempt]);
 useEffect(()=>{if(data?.versi&&'serviceWorker'in navigator)void navigator.serviceWorker.register('/timbangan/sw.js?v='+encodeURIComponent(data.versi),{scope:'/timbangan/'}).catch(()=>{});},[data?.versi]);
 useEffect(()=>{if(!data)return;let busy=false;const abort=new AbortController();const verify=async()=>{if(busy||document.visibilityState!=='visible')return;busy=true;try{const c=await read<Context>('konteks',abort.signal);if(c.scope!==data.scope)throw new ApiError(409,'Sesi berubah. Isian tetap disimpan di perangkat.');}catch(e){if(!abort.signal.aborted&&e instanceof ApiError&&[401,403,409].includes(e.status)){setDenied(true);setError(e);}}finally{busy=false;}};const timer=setInterval(()=>void verify(),15000);window.addEventListener('pageshow',verify);document.addEventListener('visibilitychange',verify);return()=>{abort.abort();clearInterval(timer);window.removeEventListener('pageshow',verify);document.removeEventListener('visibilitychange',verify);};},[data]);
 const params=new URLSearchParams(location.search),fail=(e:ApiError)=>{setDenied(true);setError(e);};
 return <TeraFlowShell context={denied?undefined:data} activePath={'/timbangan/jasa/'+kind} title="Timbang pertama — JASA" subtitle={denied?'Periksa sesi':data?.nama||'Pos Timbang'} wide backHref="/timbangan/" backLabel="Beranda" breadcrumbItems={[{label:'Beranda',href:'/timbangan/'},{label:'Timbang pertama'}]}><main id="main" className="isi">
 {params.get('ok')&&<div className="pesan pesan--ok">{params.get('ok')}</div>}{params.get('err')&&<div className="pesan pesan--err" role="alert">{params.get('err')}</div>}
 {error&&<section className="pesan pesan--err" role="alert"><p>{error.message}</p>{denied||error instanceof ApiError&&[401,403,409].includes(error.status)?<a href={'/timbangan/masuk?next='+encodeURIComponent(location.pathname+location.search)}>Periksa sesi</a>:<><button className="tbl halus" type="button" onClick={()=>{if(data){location.reload();return;}setError(undefined);setAttempt(n=>n+1);}}>Coba lagi</button> <a href={nativeShippingAddress()}>Buka tampilan lama</a></>}</section>}
 {!data&&!error&&<p role="status">Menyiapkan halaman…</p>}
 <div hidden={denied}>{data&&<FirstForm data={data} denied={denied} onSessionError={fail}/>}</div>
 </main></TeraFlowShell>;
}
