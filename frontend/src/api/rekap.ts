import {ApiError} from './antrean';
import type {components} from './rekap-generated';
export type Context=components['schemas']['Context'];
export type Report=components['schemas']['Report'];
export type Page=components['schemas']['Page'];
export type Record=components['schemas']['Record'];
export type Filters={dari:string;sampai:string;size:10|20|50|100;page:number;position:number};
export function filters(p:URLSearchParams,defaults:{dari:string;sampai:string}):Filters{
 const size=Number(p.get('batas')||20),page=Number(p.get('halaman')||1),position=Number(p.get('posisi')||0);
 return {dari:p.get('dari')||defaults.dari,sampai:p.get('sampai')||defaults.sampai,size:([10,20,50,100].includes(size)?size:20) as Filters['size'],page:Number.isInteger(page)&&page>0&&page<=2147483647?page:1,position:Number.isSafeInteger(position)&&position>0?position:0};
}
export function query(f:Filters,page=f.page){return new URLSearchParams({tab:'rekap',dari:f.dari,sampai:f.sampai,halaman:String(page),batas:String(f.size)});}
export function nativeAddress(){const q=new URLSearchParams(location.search);q.set('mode','native');return '/timbangan/laporan?'+q;}
export async function readReport<T>(path:string,signal:AbortSignal,scope?:string):Promise<T>{
 let res:Response;
 try{res=await fetch('/timbangan/api/v1/rekap'+path,{credentials:'same-origin',cache:'no-store',redirect:'error',signal,headers:{Accept:'application/json',...(scope?{'X-TeraFlow-Scope':scope}:{})}});}
 catch(e){if(e instanceof Error&&e.name==='AbortError')throw e;throw new ApiError(503,'Tidak terhubung. Periksa koneksi, lalu coba lagi.');}
 if(!res.ok){let message='Laporan belum dapat dibaca. Coba lagi.';try{message=(await res.json()).message||message;}catch{}throw new ApiError(res.status,message);}
 if(!res.headers.get('content-type')?.includes('application/json'))throw new ApiError(503,'Respons laporan belum tersedia.');
 const body=await res.text();if(body.length>1024*1024)throw new ApiError(503,'Respons laporan terlalu besar.');
 let data;try{data=JSON.parse(body);}catch{throw new ApiError(503,'Respons laporan belum tersedia.');}
 if(!data||data.contract!==1||typeof data.scope!=='string'||(scope&&data.scope!==scope))throw new ApiError(409,'Sesi berubah. Muat ulang laporan.');
 const count=(v:unknown)=>Number.isSafeInteger(v)&&Number(v)>=0;
 const text=(v:unknown)=>typeof v==='string';
 const period=(v:unknown)=>!!v&&typeof v==='object'&&text((v as {dari?:unknown}).dari)&&text((v as {sampai?:unknown}).sampai);
 let valid=false;
 if(path.startsWith('/konteks'))valid=period(data.defaults)&&text(data.akun)&&text(data.nama)&&text(data.peran)&&text(data.zona)&&text(data.versi)&&Array.isArray(data.navigasi)&&data.navigasi.every((n:{href?:unknown;label?:unknown})=>n&&text(n.href)&&String(n.href).startsWith('/timbangan/')&&text(n.label));
 else if(path.startsWith('/selisih'))valid=period(data.filter)&&count(data.total)&&count(data.halaman)&&data.halaman>0&&[10,20,50,100].includes(data.ukuran)&&Array.isArray(data.baris)&&data.baris.length<=data.ukuran&&data.baris.every((r:Record)=>r&&count(r.id)&&r.id>0&&['kode','pihak','tanggal','jenis','status_label'].every(k=>text(r[k as keyof Record]))&&(r.selisih_kg===null||text(r.selisih_kg))&&(r.nomor_polisi===null||text(r.nomor_polisi))&&(r.pemeriksaan===null||text(r.pemeriksaan)));
 else valid=period(data.filter)&&data.ringkasan&&['jumlah','tiket_terbuka','perlu_periksa','pemeriksaan_terbuka','jumlah_pemeriksaan_terbuka'].every(k=>count(data.ringkasan[k]))&&['masuk_kg','keluar_kg','total_barang_kg','total_selisih_kg'].every(k=>text(data.ringkasan[k])&&/^-?\d+\.\d{3}$/.test(data.ringkasan[k]));
 if(!valid)throw new ApiError(503,'Data laporan belum lengkap. Coba lagi.');
 return data as T;
}
export function detail(row:Record,f:Filters,page:number){const q=query(f,page);q.set('posisi',String(row.id));return '/timbangan/transaksi/'+row.id+'?kembali='+encodeURIComponent('/timbangan/laporan?'+q);}
export function unique(pages:Page[]){const seen=new Set<number>();return pages.flatMap(p=>p.baris.filter(r=>{if(seen.has(r.id))return false;seen.add(r.id);return true;}).map(row=>({row,page:p.halaman})));}
