import {ApiError} from './antrean';
import type {components} from './operator-generated';

export type HistoryFilters=components['schemas']['HistoryFilters'];
export type HistoryRow=components['schemas']['HistoryRow'];
export type HistoryResponse=components['schemas']['HistoryResponse'];
export type HistoryQuery=HistoryFilters&{hal:number;per_halaman:10|20|50|100;posisi:number};
export const historySizes=[10,20,50,100] as const;
const fields=['dari','sampai','arah','jenis','status','tiket','cari'] as const;
const last=(p:URLSearchParams,k:string)=>p.getAll(k).at(-1)||'';
export function historyQuery(p:URLSearchParams):HistoryQuery{
 const n=Number(last(p,'per_halaman')),page=Number(last(p,'hal')),position=Number(last(p,'posisi'));
 return{...Object.fromEntries(fields.map(k=>[k,last(p,k)])) as HistoryFilters,hal:Number.isSafeInteger(page)&&page>0?page:1,per_halaman:historySizes.includes(n as typeof historySizes[number])?n as typeof historySizes[number]:20,posisi:Number.isSafeInteger(position)&&position>0?position:0};
}
export function historyParams(q:HistoryQuery,page=q.hal){
 const p=new URLSearchParams({hal:String(page),per_halaman:String(q.per_halaman)});
 for(const k of fields)if(q[k])p.set(k,q[k]);
 return p;
}
export function historyAddress(q:HistoryQuery,page=q.hal,position=0){const p=historyParams(q,page);if(position)p.set('posisi',String(position));return '/timbangan/transaksi?'+p;}
export function historyTarget(path:string,q:HistoryQuery,page=q.hal){return '/timbangan'+path+'?'+new URLSearchParams({kembali:historyAddress(q,page)});}
export function historyNative(){const p=new URLSearchParams(location.search);p.set('mode','native');return '/timbangan/transaksi?'+p;}
export function historyCsv(f:HistoryFilters){return '/timbangan/ekspor.csv?'+new URLSearchParams({dari:f.dari,sampai:f.sampai});}
const unavailable=()=>new ApiError(503,'Riwayat timbang belum dapat dibaca. Coba lagi.');
const obj=(x:unknown):x is Record<string,unknown>=>x!==null&&typeof x==='object'&&!Array.isArray(x);
const exact=(x:unknown,keys:string[])=>obj(x)&&Object.keys(x).length===keys.length&&keys.every(k=>Object.hasOwn(x,k));
const str=(x:unknown):x is string=>typeof x==='string';
const nullable=(x:unknown)=>x===null||str(x);
const count=(x:unknown)=>Number.isSafeInteger(x)&&Number(x)>=0;
const positive=(x:unknown)=>count(x)&&Number(x)>0;
const rowKeys=['id','kode','nomor_polisi','pihak_tampil','jenis_tampil','arah_tampil','jasa','partai','langkah','tanggal_tampil','jam_tampil','berat_tampil','sementara','selisih_tampil','warn','status_tampil','status_tone','kontrol_tampil','pemeriksaan_tampil','can_print','lanjut'];
function row(x:unknown){
 if(!exact(x,rowKeys)||!obj(x))return false;
 return positive(x.id)&&count(x.langkah)&&['kode','pihak_tampil','jenis_tampil','arah_tampil','tanggal_tampil','jam_tampil','status_tampil','kontrol_tampil'].every(k=>str(x[k]))&&['nomor_polisi','berat_tampil','selisih_tampil','pemeriksaan_tampil'].every(k=>nullable(x[k]))&&['jasa','partai','sementara','warn','can_print'].every(k=>typeof x[k]==='boolean')&&['netral','aman'].includes(String(x.status_tone))&&[null,'partai','truk'].includes(x.lanjut as null|string);
}
export async function readHistory(q:HistoryQuery,signal:AbortSignal,scope?:string):Promise<HistoryResponse>{
 const control=new AbortController(),abort=()=>control.abort(signal.reason);signal.addEventListener('abort',abort,{once:true});if(signal.aborted)abort();
 const timer=setTimeout(()=>control.abort(new DOMException('Pembacaan terlalu lama.','TimeoutError')),15000);
 try{return await readHistoryRequest(q,control.signal,scope);}catch(e){if(signal.aborted)throw signal.reason;if(control.signal.aborted)throw new ApiError(503,'Pembacaan terlalu lama. Coba lagi.');throw e;}finally{clearTimeout(timer);signal.removeEventListener('abort',abort);}
}
async function readHistoryRequest(q:HistoryQuery,signal:AbortSignal,scope?:string):Promise<HistoryResponse>{
 let response:Response;
 try{response=await fetch('/timbangan/api/v1/riwayat?'+historyParams(q),{credentials:'same-origin',cache:'no-store',redirect:'error',signal,headers:{Accept:'application/json',...(scope?{'X-TeraFlow-Scope':scope}:{})}});}catch(e){if(signal.aborted||(e instanceof Error&&e.name==='AbortError'))throw e;throw unavailable();}
 if(!response.ok)throw new ApiError(response.status,[401,403,409].includes(response.status)?'Sesi atau izin berubah. Periksa sesi sebelum melanjutkan.':'Riwayat timbang belum dapat dibaca. Coba lagi.');
 if(!response.headers.get('content-type')?.includes('application/json'))throw unavailable();
 const raw=await response.text();signal.throwIfAborted();if(raw.length>2097152)throw unavailable();
 let v:unknown;try{v=JSON.parse(raw);}catch{throw unavailable();}
 if(!obj(v)||v.contract!==1||!str(v.scope)||!v.scope||(scope&&scope!==v.scope))throw new ApiError(409,'Sesi berubah. Muat ulang riwayat.');
 if(!exact(v,['contract','scope','akun','nama','peran','zona','versi','navigasi','perangkat','skema','can_csv','can_delete','filter','pagination','context','periode_tampil','jenis','status_choices','rows','belum_ada','pencarian_lama'])||!['akun','nama','peran','zona','versi','perangkat','context','periode_tampil'].every(k=>str(v[k]))||!v.context||typeof v.can_csv!=='boolean'||typeof v.can_delete!=='boolean'||typeof v.belum_ada!=='boolean')throw unavailable();
 if(!Array.isArray(v.navigasi)||v.navigasi.some(n=>!exact(n,['href','label'])||!str(n.href)||!n.href.startsWith('/timbangan/')||!str(n.label)))throw unavailable();
 if(!(v.skema===null||(exact(v.skema,['keadaan','revisi','head'])&&obj(v.skema)&&str(v.skema.keadaan)&&nullable(v.skema.revisi)&&nullable(v.skema.head))))throw unavailable();
 if(!exact(v.filter,[...fields])||!obj(v.filter)||!Object.values(v.filter).every(str))throw unavailable();
 const p=v.pagination;
 if(!exact(p,['hal','per_halaman','total','jumlah_halaman'])||!obj(p)||!positive(p.hal)||!count(p.total)||!historySizes.includes(p.per_halaman as typeof historySizes[number])||p.per_halaman!==q.per_halaman||p.jumlah_halaman!==Math.max(1,Math.ceil(Number(p.total)/Number(p.per_halaman)))||p.hal!==Math.min(q.hal,Number(p.jumlah_halaman)))throw unavailable();
 if(!Array.isArray(v.jenis)||v.jenis.some(j=>!exact(j,['kode','nama','status'])||!str(j.kode)||!str(j.nama)||!str(j.status))||!Array.isArray(v.status_choices)||v.status_choices.some(s=>!exact(s,['kode','nama'])||!str(s.kode)||!str(s.nama))||!Array.isArray(v.rows)||!v.rows.every(row)||v.rows.length>q.per_halaman||new Set(v.rows.map(r=>r.id)).size!==v.rows.length)throw unavailable();
 if(!(v.pencarian_lama===null||(exact(v.pencarian_lama,['dari','sampai','dari_tampil','sampai_tampil'])&&obj(v.pencarian_lama)&&Object.values(v.pencarian_lama).every(str))))throw unavailable();
 signal.throwIfAborted();return v as HistoryResponse;
}
export function validateHistoryAppend(first:HistoryResponse,previous:HistoryResponse,next:HistoryResponse,ids:Set<number>){
 if(next.scope!==first.scope||next.context!==first.context||next.versi!==first.versi||next.can_csv!==first.can_csv||next.can_delete!==first.can_delete||next.pagination.total!==first.pagination.total||next.pagination.per_halaman!==first.pagination.per_halaman||next.pagination.hal!==previous.pagination.hal+1||!next.rows.length||next.rows.some(r=>ids.has(r.id)))throw new ApiError(409,'Daftar atau sesi berubah. Muat ulang untuk membaca hasil terbaru.');
}
