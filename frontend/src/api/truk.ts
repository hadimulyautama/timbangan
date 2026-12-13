import {ApiError} from './antrean';
import type {components} from './operator-generated';
export {ApiError};
export type TrukFilters={q:string;kegiatan:string;size:10|20|50|100;page:number;position:number};
export type TrukTicket=components['schemas']['TruckTicket'];
export type TrukPage=components['schemas']['TruckResponse'];
const sizes=[10,20,50,100];
export function trukFilters(p:URLSearchParams):TrukFilters{
 const size=Number(p.get('batas')||20),page=Number(p.get('halaman')||1),position=Number(p.get('posisi')||0);
 return {q:(p.get('q')||'').trim(),kegiatan:p.get('kegiatan')||'',size:(sizes.includes(size)?size:20) as TrukFilters['size'],page:Number.isInteger(page)&&page>0&&page<=2147483647?page:1,position:Number.isSafeInteger(position)&&position>0?position:0};
}
export function trukQuery(f:TrukFilters,page=f.page){return new URLSearchParams({tab:'truk',q:f.q,kegiatan:f.kegiatan,batas:String(f.size),halaman:String(page)});}
export function trukReturn(t:TrukTicket,f:TrukFilters,page:number){const p=trukQuery(f,page);p.set('posisi',String(t.id));return '/timbangan/tiket?'+p;}
export function trukDetail(t:TrukTicket,f:TrukFilters,page:number){return '/timbangan/tiket/'+t.id+'?kembali='+encodeURIComponent(trukReturn(t,f,page));}
export function rememberTruk(t:TrukTicket,f:TrukFilters,page:number){history.replaceState(history.state,'',trukReturn(t,f,page));}
const record=(v:unknown):v is Record<string,unknown>=>typeof v==='object'&&v!==null&&!Array.isArray(v);
const text=(v:unknown):v is string=>typeof v==='string';const count=(v:unknown):v is number=>typeof v==='number'&&Number.isSafeInteger(v)&&v>=0;
const nullable=(v:unknown)=>v===null||text(v);
export function validateTrukPage(v:unknown,scope?:string):TrukPage{
 if(!record(v)||v.contract!==1||!text(v.scope)||!v.scope||!text(v.akun)||!(/^[1-9][0-9]*$/).test(v.akun)||!['nama','peran','zona','versi'].every(k=>text(v[k]))||!Array.isArray(v.navigasi)||!v.navigasi.every(n=>record(n)&&text(n.href)&&text(n.label)))throw new ApiError(503,'Respons daftar belum tersedia. Coba lagi.');
 if(scope&&v.scope!==scope)throw new ApiError(409,'Sesi berubah. Periksa sesi sebelum melanjutkan.');
 if(!record(v.filter)||!text(v.filter.q)||!text(v.filter.kegiatan)||(typeof v.filter.batas!=='number'||!sizes.includes(v.filter.batas))||!count(v.halaman)||v.halaman<1||v.halaman>2147483647||(typeof v.ukuran!=='number'||!sizes.includes(v.ukuran))||v.ukuran!==v.filter.batas||!['total','truk','partai'].every(k=>count(v[k]))||!Array.isArray(v.pilihan_kegiatan)||!v.pilihan_kegiatan.every(k=>record(k)&&text(k.kode)&&text(k.label))||!Array.isArray(v.baris)||v.baris.length>Number(v.ukuran)||!v.baris.every(t=>record(t)&&count(t.id)&&t.id>0&&['kode','pihak','jenis_kode','jenis','arah','waktu','waktu_tampil','kegiatan'].every(k=>text(t[k]))&&nullable(t.nomor_polisi)&&nullable(t.waktu_sistem)&&typeof t.jasa==='boolean'&&typeof t.lama==='boolean'))throw new ApiError(503,'Respons daftar belum tersedia. Coba lagi.');
 return v as TrukPage;
}
export async function readTruk(f:TrukFilters,page:number,signal:AbortSignal,scope?:string):Promise<TrukPage>{
 const p=trukQuery(f,page);p.delete('tab');let r:Response;
 try{r=await fetch('/timbangan/api/v1/antrean/truk?'+p,{credentials:'same-origin',cache:'no-store',redirect:'error',signal,headers:{Accept:'application/json',...(scope?{'X-TeraFlow-Scope':scope}:{})}});}catch(e){if(e instanceof Error&&e.name==='AbortError')throw e;throw new ApiError(503,'Tidak terhubung. Periksa koneksi, lalu coba lagi.');}
 if(!r.ok){let message='Daftar belum dapat dimuat. Coba lagi.';try{const body=await r.json();if(typeof body.message==='string')message=body.message;}catch{}throw new ApiError(r.status,message);}
 if(!r.headers.get('content-type')?.includes('application/json'))throw new ApiError(503,'Respons daftar belum tersedia. Coba lagi.');
 let value:unknown;try{value=await r.json();}catch{throw new ApiError(503,'Respons daftar belum tersedia. Coba lagi.');}return validateTrukPage(value,scope);
}
export function uniqueTruk(pages:TrukPage[]){const seen=new Set<number>();return pages.flatMap(p=>p.baris.filter(t=>{if(seen.has(t.id))return false;seen.add(t.id);return true;}).map(ticket=>({ticket,page:p.halaman})));}
