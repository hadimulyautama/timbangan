import {useEffect,useState,type ReactNode} from 'react';
import {useQuery} from '@tanstack/react-query';
import {readCatalog} from '../../api/pengaturan';
import {ApiError} from '../../api/antrean';
import {TeraFlowShell} from '../../components/TeraFlowShell';
const icons:Record<string,ReactNode>={"akun":<><circle cx="12" cy="8" r="4"/><path d="M4 22v-3a8 8 0 0 1 16 0v3"/></>,"printer":<><path d="M6 8V3h12v5M6 17H3V8h18v9h-3M6 14h12v8H6z"/></>,"aturan":<><path d="M12 3v18M7 21h10M3 7h18M5 7l-4 8h8zM19 7l-4 8h8z"/></>,"pihak":<><rect x="3" y="3" width="18" height="18" rx="3"/><circle cx="12" cy="9" r="3"/><path d="M7 19a5 5 0 0 1 10 0"/></>,"pengguna":<><circle cx="9" cy="8" r="3"/><path d="M2 21v-3a7 7 0 0 1 14 0v3M17 5a3 3 0 0 1 0 6M18 14a5 5 0 0 1 4 5v2"/></>,"sistem":<><path d="M4 6h16M4 12h16M4 18h16"/><circle cx="8" cy="6" r="2"/><circle cx="16" cy="12" r="2"/><circle cx="10" cy="18" r="2"/></>};

export function CatalogPage(){
 const [visible,setVisible]=useState(document.visibilityState==='visible');
 const data=useQuery({queryKey:['settings-catalog'],queryFn:({signal})=>readCatalog(signal),enabled:visible,retry:false,gcTime:0,staleTime:0,refetchOnWindowFocus:'always'});
 useEffect(()=>{const sync=()=>{setVisible(document.visibilityState==='visible');if(document.visibilityState==='visible')void data.refetch();};document.addEventListener('visibilitychange',sync);window.addEventListener('pageshow',sync);return()=>{document.removeEventListener('visibilitychange',sync);window.removeEventListener('pageshow',sync);};},[]);
 const catalog=visible&&!data.isError&&!data.isFetching?data.data:undefined;
 const denied=data.error instanceof ApiError&&[401,403,409].includes(data.error.status);
 return <TeraFlowShell context={catalog} loading={visible&&!data.isError&&data.isFetching} activePath="/timbangan/pengaturan" title="Pengaturan" subtitle={catalog?catalog.nama+' · '+catalog.perangkat:'Pos Timbang'}>
  <main className="isi"><div className="set-halaman" data-pengaturan data-bagian="">
   {catalog?.skema?.keadaan==='tertinggal'&&<div className="pesan pesan--err" role="alert"><b>Migrasi belum dijalankan — jalankan <code>alembic upgrade head</code>.</b> Basis data masih di revisi {catalog.skema.revisi}, kode ini sudah {catalog.skema.head}. Sampai selaras, sebagian pencatatan akan gagal dengan galat yang tak menyebut sebabnya.</div>}
   {catalog?.skema?.keadaan==='kode_lama'&&<div className="pesan pesan--err" role="alert"><b>Kode yang berjalan lebih lama dari basis datanya.</b> Basis data di revisi {catalog.skema.revisi} yang tak dikenal kode ini ({catalog.skema.head}) — deploy terbaru belum sampai ke sini, atau layanan ini belum dimulai ulang.</div>}
   <h1>Pengaturan</h1>
   {data.error?<div className="pesan pesan--err" role="alert"><p>{data.error.message}</p>{denied?<a href="/timbangan/masuk?next=%2Ftimbangan%2Fpengaturan">Periksa sesi</a>:<><button className="tbl" onClick={()=>void data.refetch()}>Coba lagi</button> <a href="/timbangan/pengaturan?mode=native">Buka pengaturan lama</a></>}</div>:!catalog?<p role="status">Memuat kategori…</p>:<><p className="bantu">Pilih bagian yang ingin Anda lihat atau ubah.</p><nav className="kartu set-kategori" aria-label="Kategori pengaturan">{catalog.kategori.map(item=><a href={'/timbangan/pengaturan?bagian='+item.kode} className="set-kategori__baris" key={item.kode}><span className="set-ikon" aria-hidden="true"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round">{icons[item.kode]}</svg></span><span><strong>{item.nama}</strong><small>{item.ket}</small></span><span aria-hidden="true">›</span></a>)}</nav></>}
  </div></main>
 </TeraFlowShell>;
}
