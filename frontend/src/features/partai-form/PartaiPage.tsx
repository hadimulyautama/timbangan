import {useEffect,useRef,useState} from 'react';
import {useParams} from 'react-router-dom';
import {ApiError,read,type Context} from '../../api/antrean';
import {readPartai,type Answer} from '../../api/partai-form';
import {TeraFlowShell} from '../../components/TeraFlowShell';
import {attachLegacyQueue} from '../barang-masuk/legacyQueue';
import {SupplierChoice} from '../barang-masuk/SupplierChoice';
const closeMessage='Tutup tiket ini? Setelah ditutup, timbangan tidak bisa ditambah lagi.';
function nativeAddress(){const u=new URL(location.href);u.searchParams.set('mode','native');return u.pathname+u.search+u.hash;}
/** Synchronous rows preserve Native IndexedDB restore's click-until-count loop.
 * Only labels/DOM change here; raw values and totals belong to the server. */
export function bindWeightRows(form:HTMLFormElement,stored:number){
 const list=form.querySelector<HTMLElement>('#berat-daftar')!,button=form.querySelector<HTMLButtonElement>('#tambah-berat')!;
 const number=()=>{list.querySelectorAll<HTMLElement>('.berat-baris').forEach((row,i)=>{const input=row.querySelector('input')!,label=row.querySelector<HTMLLabelElement>('[data-nomor]')!;input.id='f-berat-'+(i+1);label.htmlFor=input.id;label.textContent=String(stored+i+1).padStart(2,'0');label.setAttribute('aria-label','Berat timbangan '+(stored+i+1)+' dalam kg');});};
 const add=()=>{const row=list.querySelector('.berat-baris')!.cloneNode(true) as HTMLElement;row.querySelector('input')!.value='';list.append(row);number();row.querySelector('input')!.focus();};
 button.addEventListener('click',add);form.addEventListener('draf-dipulihkan',number);number();
 return()=>{button.removeEventListener('click',add);form.removeEventListener('draf-dipulihkan',number);};
}
function PartaiContext({name}:{name:string}){return <div className="konteks"><svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="#3a352c" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round"><path d="M12 3v18"/><path d="M5 7h14"/><path d="M5 7l-3 7h6z"/><path d="M19 7l-3 7h6z"/></svg><div style={{flexGrow:1,minWidth:0}}><div className="konteks__nama">{name}</div><div className="konteks__aturan">Timbangan kecil · angka apa adanya</div></div></div>;}
export function PartaiForm({data,denied}:{data:Answer;denied:boolean}){
 const c=data.formulir!,t=c.ticket,form=useRef<HTMLFormElement>(null),[error,setError]=useState('');
 useEffect(()=>{let live=true;const f=form.current!,unbind=bindWeightRows(f,t?.langkah.length||0);document.body.classList.add('tf-formulir');
 void attachLegacyQueue(f,data.akun,data.versi).catch(e=>{if(live)setError(e.message);});return()=>{live=false;unbind();document.body.classList.remove('tf-formulir');};},[data,t]);
 useEffect(()=>{if(denied)form.current!.inert=true;},[denied]);
 return <>

 {t&&<><div className="kartu"><div className="baris"><span>Nomor transaksi</span><b>{t.kode}</b></div><a href={t.detail_href} className="tbl halus kecil">Detail tiket</a><div className="baris"><span>{t.pihak}</span><b style={{fontFamily:'var(--teks)',fontSize:14}}>{c.nama}</b></div></div>
 <div className="hasil hasil--aman"><div className="hasil__angka">{t.total} <span className="sat">kg</span></div><div className="hasil__ket">{t.langkah.length} kali timbang · belum ditutup</div></div>
 <div className="kartu"><div className="kartu__judul">Sudah ditimbang</div>{t.langkah.map(p=><div className="baris" key={p.urutan}><span><b style={{fontFamily:'var(--mono)'}}>{String(p.urutan).padStart(2,'0')}</b>  {p.berat} kg <span className="bantu">· {p.waktu}</span></span>{p.hapus_action&&<form method="post" action={p.hapus_action} style={{display:'inline'}} onSubmit={e=>{if(denied||!confirm('Hapus timbangan '+p.berat+' kg?'))e.preventDefault();}}><input type="hidden" name="urutan" value={p.urutan}/><button className="tbl halus kecil" disabled={denied}>Hapus</button></form>}</div>)}</div></>}
 {error&&<div role="alert" className="pesan pesan--err">{error} <a href={nativeAddress()}>Buka tampilan lama</a></div>}
 <form ref={form} method="post" action={c.action} data-simpan-luring>
 <input type="hidden" name="kunci" ref={el=>{if(el&&!el.value)el.value=c.kunci;}}/>
 {!t&&<><SupplierChoice choices={c.pihak} labelText={c.pihak_label} fieldName="supplier_id"/><div className="bantu">Wajib dipilih dari daftar Kledo. Belum muncul? Minta Admin menekan <b>Perbarui Kontak</b> di Pengaturan, lalu muat ulang layar ini.</div></>}
 <div className="grup" style={{marginTop:18}}><div className="lbl" id="berat-judul">{t?'Timbangan berikutnya':'Berat timbangan'}</div><div id="berat-daftar" style={{display:'flex',flexDirection:'column',gap:8}}><div className="berat-baris" style={{display:'flex',gap:8,alignItems:'center'}}><label className="bantu" htmlFor="f-berat-1" style={{minWidth:22,fontFamily:'var(--mono)'}} data-nomor>1</label><input className="fld" id="f-berat-1" name="berat_kg" type="text" inputMode="decimal" aria-describedby="berat-bantu" autoComplete="off" placeholder="kg" style={{flex:1,minWidth:0}}/></div></div><button type="button" className="tbl halus" id="tambah-berat" style={{marginTop:8}}>+ Tambah timbangan</button><div className="bantu" id="berat-bantu">Angka apa adanya, tanpa dibulatkan. Gunakan koma untuk desimal, misalnya 12,345 kg. Kolom kosong diabaikan.</div></div>
 <div className="grup"><label className="lbl" htmlFor="f-jumlah_karung">Jumlah karung total</label><div className="sat"><input className="fld" id="f-jumlah_karung" name="jumlah_karung" type="text" inputMode="numeric" defaultValue={t?.jumlah_karung||''} required data-jumlah-karung/><span>karung</span></div><div className="bantu">Total seluruh karung pada tiket ini. Wajib diisi saat timbang selesai.</div></div>
 <div style={{display:'flex',flexDirection:'column',gap:8,marginTop:6}}><button type="submit" name="aksi" value="sementara" formNoValidate className="tbl halus blok" data-sibuk="Menyimpan…">Simpan sementara</button><button type="submit" name="aksi" value="selesai" className="tbl blok" data-sibuk="Menutup…" onClick={e=>{if(!confirm(closeMessage))e.preventDefault();}}>Timbang selesai</button></div>
 </form><p className="bantu" style={{marginTop:14}}><b>Simpan sementara</b> menaruh tiket ini di daftar tiket terbuka — barang yang datang menyusul, bahkan besok, tetap masuk ke kode yang sama. <b>Timbang selesai</b> menutupnya dan menjumlahkan seluruh timbangan.</p>
 </>;
}
export function PartaiPage({continuing=false}:{continuing?:boolean}){
 const {kind='',id=''}=useParams(),[data,setData]=useState<Answer>(),[error,setError]=useState<Error>(),[denied,setDenied]=useState(false),[attempt,setAttempt]=useState(0),initial=useRef(location.pathname);
 useEffect(()=>{if(location.pathname!==initial.current){location.assign(location.href);return;}const abort=new AbortController();void readPartai(continuing?id:kind.toUpperCase(),continuing,abort.signal).then(d=>{if(abort.signal.aborted)return;if(d.redirect){location.replace(d.redirect);return;}setData(d);document.title='Partai kecil · '+(d.formulir?.ticket?.kode||d.formulir?.nama||'')+' · TeraFlow';}).catch(e=>{if(!abort.signal.aborted)setError(e);});return()=>abort.abort();},[kind,id,continuing,attempt]);
 useEffect(()=>{if(data?.versi&&'serviceWorker'in navigator)void navigator.serviceWorker.register('/timbangan/sw.js?v='+encodeURIComponent(data.versi),{scope:'/timbangan/'}).catch(()=>{});},[data?.versi]);
 useEffect(()=>{if(!data)return;let busy=false;const abort=new AbortController();const verify=async()=>{if(busy||document.visibilityState!=='visible')return;busy=true;try{const c=await read<Context>('konteks',abort.signal);if(c.scope!==data.scope)throw new ApiError(409,'Sesi berubah. Isian tetap disimpan di perangkat.');}catch(e){if(!abort.signal.aborted&&e instanceof ApiError&&[401,403,409].includes(e.status)){setDenied(true);setError(e);}}finally{busy=false;}};const timer=setInterval(()=>void verify(),15000);window.addEventListener('pageshow',verify);document.addEventListener('visibilitychange',verify);return()=>{abort.abort();clearInterval(timer);window.removeEventListener('pageshow',verify);document.removeEventListener('visibilitychange',verify);};},[data]);
 const params=new URLSearchParams(location.search),c=data?.formulir,back=c?.back_href||'/timbangan/tiket?tab=partai';
 return <TeraFlowShell context={denied?undefined:data} activePath="/timbangan/tiket" title="Timbang partai kecil" subtitle={c?.ticket?.pihak||c?.nama||'Pos Timbang'} backHref={back} backLabel="Partai kecil" breadcrumbItems={[{label:'Beranda',href:'/timbangan/'},{label:'Partai kecil',href:back},{label:'Timbang partai kecil'}]}>{c&&!denied&&<PartaiContext name={c.nama}/>}<main id="main" className="isi">
 {params.get('ok')&&<div className="pesan pesan--ok">{params.get('ok')}</div>}{params.get('err')&&<div className="pesan pesan--err" role="alert">{params.get('err')}</div>}
 {error&&<section className="pesan pesan--err" role="alert"><p>{error.message}</p>{denied||error instanceof ApiError&&[401,403,409].includes(error.status)?<a href={'/timbangan/masuk?next='+encodeURIComponent(location.pathname+location.search)}>Periksa sesi</a>:<><button type="button" className="tbl halus" onClick={()=>{if(data){location.reload();return;}setError(undefined);setAttempt(n=>n+1);}}>Coba lagi</button> <a href={nativeAddress()}>Buka tampilan lama</a></>}</section>}
 {!data&&!error&&<p role="status">Menyiapkan halaman…</p>}<div hidden={denied}>{c&&data&&<PartaiForm data={data} denied={denied}/>}</div>
 </main></TeraFlowShell>;
}
