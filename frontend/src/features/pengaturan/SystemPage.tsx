import {useEffect,useRef,useState} from 'react';
import {useQuery} from '@tanstack/react-query';
import {readSystem,type SystemSettings} from '../../api/pengaturan-sistem';
import {ApiError} from '../../api/antrean';
import {TeraFlowShell} from '../../components/TeraFlowShell';
function Parameters({rows}:{rows:SystemSettings['bukti']}){return <>{rows.map((p,i)=><div key={p.nama} style={{padding:'9px 0',...(i<rows.length-1?{borderBottom:'1px solid var(--garis)'}:{})}}><div className="baris" style={{padding:0}}><span>{p.nama}</span><b style={{fontFamily:'var(--teks)',fontSize:14,textAlign:'right',overflowWrap:'anywhere'}}>{p.nilai}</b></div><div className="bantu" style={{marginTop:3}}>{p.arti}</div><div className="bantu" style={{fontFamily:'var(--mono)',fontSize:11,marginTop:2}}>{p.env}</div></div>)}</>}
export function SystemPage(){
 const expected=useRef<string|undefined>(undefined),[visible,setVisible]=useState(document.visibilityState==='visible');
 const query=useQuery({queryKey:['settings-system'],queryFn:async({signal})=>{const data=await readSystem(signal,expected.current);expected.current=data.scope;return data;},enabled:visible,retry:false,gcTime:0,staleTime:0,refetchOnWindowFocus:'always'});
 const {refetch}=query;
 useEffect(()=>{const sync=()=>{const shown=document.visibilityState==='visible';setVisible(shown);if(shown)void refetch();};document.addEventListener('visibilitychange',sync);window.addEventListener('pageshow',sync);return()=>{document.removeEventListener('visibilitychange',sync);window.removeEventListener('pageshow',sync);};},[refetch]);
 const data=visible&&!query.isError&&!query.isFetching?query.data:undefined;
 const denied=query.error instanceof ApiError&&[401,403,409].includes(query.error.status);
 return <TeraFlowShell context={data} loading={visible&&!query.isError&&query.isFetching} activePath="/timbangan/pengaturan" title="Pengaturan" subtitle={data?data.nama+' · '+data.perangkat:'Pos Timbang'}><main className="isi"><div className="set-halaman" data-pengaturan data-bagian="sistem">
  {data?.skema?.keadaan==='tertinggal'&&<div className="pesan pesan--err" role="alert" data-uji="skema-tertinggal"><b>Migrasi belum dijalankan — jalankan <code>alembic upgrade head</code>.</b> Basis data masih di revisi {data.skema.revisi}, kode ini sudah {data.skema.head}. Sampai selaras, sebagian pencatatan akan gagal dengan galat yang tak menyebut sebabnya.</div>}
  {data?.skema?.keadaan==='kode_lama'&&<div className="pesan pesan--err" role="alert" data-uji="kode-lama"><b>Kode yang berjalan lebih lama dari basis datanya.</b> Basis data di revisi {data.skema.revisi} yang tak dikenal kode ini ({data.skema.head}) — deploy terbaru belum sampai ke sini, atau layanan ini belum dimulai ulang.</div>}
  <a className="set-kembali" href="/timbangan/pengaturan">← Pengaturan</a><h1>Sistem &amp; operasional</h1>
  {query.error?<div className="pesan pesan--err" role="alert"><p>{query.error.message}</p>{denied?<a href="/timbangan/masuk?next=%2Ftimbangan%2Fpengaturan%3Fbagian%3Dsistem">Periksa sesi</a>:<><button className="tbl" onClick={()=>void refetch()}>Coba lagi</button> <a href="/timbangan/pengaturan?bagian=sistem&mode=native">Buka sistem lama</a></>}</div>:!data?<p role="status">Memuat sistem…</p>:<>
   <div className="kartu"><h2 className="kartu__judul">Operasional</h2><a className="pilihan set-pintu" href="/timbangan/pengaturan?bagian=operasional"><div className="pilihan__isi"><div className="pilihan__nama">Alat &amp; batas operasional</div><div className="pilihan__ket">Kapasitas, kelipatan tera, waktu penguncian, dan batas foto</div><span className="lencana lencana--netral">{data.boleh_ubah_operasional?'Ubah · Super Admin':'Lihat saja'}</span></div><span aria-hidden="true">›</span></a></div>
   <div className="kartu"><div className="kartu__judul">Identitas pada bukti timbang</div><Parameters rows={data.bukti}/><div className="bantu" style={{marginTop:10}}>Diubah melalui Pengaturan PadiFlow → Data perusahaan.</div></div>
   {data.sesi!==null&&<div className="kartu"><div className="kartu__judul">Sesi &amp; keamanan</div><Parameters rows={data.sesi}/><div className="bantu" style={{marginTop:10}}>Environment — perlu nyalakan ulang service.</div></div>}
   <div className="kartu"><h2 className="kartu__judul">Versi aplikasi</h2><div className="bantu" data-uji="baris-versi" style={{textAlign:'center',marginTop:20,fontFamily:'var(--mono)',fontSize:11}}>Versi {data.aplikasi.versi} · {data.aplikasi.komit||'commit ?'} · migrasi {data.aplikasi.revisi||'?'}{data.skema&&data.skema.keadaan!=='selaras'&&<> (kode: {data.skema.head||'?'})</>}</div></div>
  </>}
 </div></main></TeraFlowShell>;
}
