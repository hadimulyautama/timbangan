import {useEffect,useRef,useState,type FormEvent} from 'react';
import {useQuery} from '@tanstack/react-query';
import {readOperational,normalizeOperationalNumber} from '../../api/pengaturan-operasional';
import {ApiError} from '../../api/antrean';
import {TeraFlowShell} from '../../components/TeraFlowShell';
export function OperationalPage(){
 const expected=useRef<string|undefined>(undefined),submitted=useRef(false),recovery=useRef<ReturnType<typeof setTimeout>|undefined>(undefined),dirty=useRef(new Set<string>());
 const [busy,setBusy]=useState(false),[visible,setVisible]=useState(document.visibilityState==='visible'),[values,setValues]=useState<Record<string,string>>({});
 const query=useQuery({queryKey:['settings-operational'],enabled:visible,queryFn:async({signal})=>{const d=await readOperational(signal,expected.current);expected.current??=d.scope;return d;},retry:false,gcTime:0,staleTime:0,refetchOnWindowFocus:false,refetchOnReconnect:false});
 const restricted=query.error instanceof ApiError&&[401,403,409].includes(query.error.status);
 const data=visible&&!query.isError&&!query.isFetching?query.data:undefined;
 useEffect(()=>{if(query.data)setValues(old=>Object.fromEntries(query.data!.parameter.map(p=>[p.kunci,dirty.current.has(p.kunci)?old[p.kunci]??p.angka??'':p.angka??''])));},[query.dataUpdatedAt]);
 useEffect(()=>{if(restricted){dirty.current.clear();setValues({});}},[restricted]);
 useEffect(()=>{const check=()=>{setVisible(document.visibilityState==='visible');if(document.visibilityState==='visible')void query.refetch();};const restore=()=>{if(recovery.current!==undefined)clearTimeout(recovery.current);recovery.current=undefined;submitted.current=false;setBusy(false);check();};document.addEventListener('visibilitychange',check);window.addEventListener('pageshow',restore);return()=>{document.removeEventListener('visibilitychange',check);window.removeEventListener('pageshow',restore);if(recovery.current!==undefined)clearTimeout(recovery.current);};},[query.refetch]);
 const submit=(e:FormEvent<HTMLFormElement>)=>{if(submitted.current||!data?.boleh_ubah){e.preventDefault();return;}submitted.current=true;setBusy(true);
  // Native app.js releases a cancelled/stalled navigation after eight seconds.
  // Keep edits and the canonical Native POST; no automatic retry is sent.
  recovery.current=setTimeout(()=>{recovery.current=undefined;submitted.current=false;setBusy(false);},8000);
 };
 return <TeraFlowShell context={data} loading={visible&&!query.error&&query.isFetching} activePath="/timbangan/pengaturan" title="Pengaturan" subtitle={data?data.nama+' · '+data.perangkat:'Pos Timbang'} backHref="/timbangan/pengaturan?bagian=sistem" backLabel="Sistem & operasional" breadcrumbItems={[{label:'Beranda',href:'/timbangan/'},{label:'Pengaturan',href:'/timbangan/pengaturan'},{label:'Sistem & operasional',href:'/timbangan/pengaturan?bagian=sistem'},{label:'Alat & batas operasional'}]}>
  <main className="isi"><div className="set-halaman" data-pengaturan data-bagian="operasional">
   <a className="set-kembali" href="/timbangan/pengaturan?bagian=sistem">← Sistem &amp; operasional</a><h1>Alat &amp; batas operasional</h1>
   {query.error?<div className="pesan pesan--err" role="alert"><p>{query.error.message}</p>{restricted?<a href="/timbangan/masuk?next=%2Ftimbangan%2Fpengaturan%3Fbagian%3Doperasional">Periksa sesi</a>:<><button className="tbl" type="button" onClick={()=>void query.refetch()}>Coba lagi</button> <a href="/timbangan/pengaturan?bagian=operasional&mode=native">Buka operasional lama</a></>}</div>:!data?<p role="status">Memuat parameter…</p>:<div className="kartu">
    <div className="bantu" style={{marginBottom:12}}>{data.boleh_ubah?'Berlaku seketika, tanpa menyalakan ulang service. Setiap perubahan tercatat di jejak audit.':'Angka yang sedang berlaku. Mengubahnya wewenang Super Admin — salah ketik di sini menolak setiap truk yang datang.'}</div>
    {data.parameter.map((p,i)=><section data-operational-key={p.kunci} key={p.kunci} style={{padding:'11px 0',...(i<data.parameter.length-1?{borderBottom:'1px solid var(--garis)'}:{})}}>
     <div className="baris" style={{padding:0}}><span>{p.nama}</span>{!data.boleh_ubah&&<b style={{fontFamily:'var(--teks)',fontSize:14}}>{p.nilai}</b>}</div><div className="bantu" id={'help-'+p.kunci} style={{marginTop:3}}>{p.arti}</div>
     {data.boleh_ubah&&<><form method="post" action="/timbangan/pengaturan" onSubmit={submit} style={{display:'flex',gap:8,alignItems:'center',flexWrap:'wrap',marginTop:8}}>
      <input type="hidden" name="kunci" value={p.kunci}/><input type="hidden" name="aksi" value="simpan"/>
      <div className="sat" style={{flex:'1 1 180px',minWidth:0}}><input className="fld" aria-label={p.nama} aria-describedby={'help-'+p.kunci} name="nilai" inputMode="decimal" autoComplete="off" data-berat="" value={values[p.kunci]??p.angka??''} onChange={e=>{dirty.current.add(p.kunci);setValues(v=>({...v,[p.kunci]:e.target.value}));}} onBlur={e=>setValues(v=>({...v,[p.kunci]:normalizeOperationalNumber(e.target.value)}))}/><span>{p.satuan}</span></div>
      <button type="submit" className="tbl kecil" style={{height:52}} disabled={busy}>Simpan</button>
     </form><div className="baris" style={{padding:'4px 0 0',flexWrap:'wrap',gap:8}}><span style={{fontSize:12}}>Batas wajar {p.batas} · bawaan {p.bawaan} {p.satuan}</span>{p.boleh_reset&&<form method="post" action="/timbangan/pengaturan" onSubmit={submit}><input type="hidden" name="kunci" value={p.kunci}/><input type="hidden" name="aksi" value="bawaan"/><button className="tbl halus kecil" type="submit" disabled={busy}>Kembalikan bawaan</button></form>}</div></>}
     <div className="bantu" style={{fontFamily:'var(--mono)',fontSize:11,marginTop:4,overflowWrap:'anywhere'}}>{p.env}{p.asal==='data'&&' · disetel dari layar'}</div>
    </section>)}
    <div className="bantu" style={{marginTop:10}}>{data.catatan}</div>
   </div>}
  </div></main>
 </TeraFlowShell>;
}
