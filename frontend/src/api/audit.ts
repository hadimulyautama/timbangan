import {ApiError} from './antrean';
import type {components} from './audit-generated';
export type AuditPageData=components['schemas']['AuditPage'];
const object=(v:unknown):v is Record<string,unknown>=>v!==null&&typeof v==='object'&&!Array.isArray(v);
const exact=(v:unknown,keys:string[])=>object(v)&&Object.keys(v).length===keys.length&&keys.every(k=>Object.hasOwn(v,k));
const text=(v:unknown)=>typeof v==='string';
const nullable=(v:unknown)=>v===null||text(v);
const integer=(v:unknown,min=0)=>Number.isSafeInteger(v)&&Number(v)>=min;
const pairs=(v:unknown)=>Array.isArray(v)&&v.every(p=>exact(p,['label','nilai'])&&text(p.label)&&text(p.nilai));
const pageLink=(v:unknown)=>v===null||(text(v)&&String(v).startsWith('/timbangan/audit?')&&!String(v).includes('#'));
export function decodeAudit(value:unknown,scope?:string):AuditPageData{
 const v=value as AuditPageData;
 if(!object(v)||v.contract!==1||!text(v.scope)||!v.scope||(scope&&v.scope!==scope))throw new ApiError(409,'Sesi berubah. Muat ulang jejak audit.');
 if(!exact(v,['contract','scope','akun','nama','peran','zona','versi','navigasi','filter','halaman','per_halaman','total','baris','aksi_ada','orang','sebelumnya','berikutnya','kembali'])||!['akun','nama','peran','zona','versi'].every(k=>text(v[k as keyof AuditPageData]))||!Array.isArray(v.navigasi)||v.navigasi.some(n=>!exact(n,['href','label'])||!text(n.href)||!n.href.startsWith('/timbangan/')||!text(n.label))||!exact(v.filter,['dari','sampai','aksi','oleh','cari'])||!Object.values(v.filter).every(text)||!integer(v.halaman,1)||![10,20,50,100].includes(v.per_halaman)||!integer(v.total)||!Array.isArray(v.baris)||v.baris.length>v.per_halaman||v.baris.some(r=>!exact(r,['id','waktu','oleh','penanda','aksi','nada','objek','ringkasan','perangkat','ip','sebelum','sesudah'])||!integer(r.id,1)||!['waktu','oleh','aksi','objek'].every(k=>text(r[k as keyof typeof r]))||![null,'sistem','akun dihapus'].includes(r.penanda)||!['netral','hati','bahaya'].includes(r.nada)||!nullable(r.ringkasan)||!nullable(r.perangkat)||!nullable(r.ip)||!pairs(r.sebelum)||!pairs(r.sesudah))||!Array.isArray(v.aksi_ada)||!v.aksi_ada.every(text)||!Array.isArray(v.orang)||v.orang.some(o=>!exact(o,['id','nama'])||!integer(o.id,1)||!text(o.nama))||!pageLink(v.sebelumnya)||!pageLink(v.berikutnya)||v.kembali!=='/timbangan/pengaturan?bagian=pengguna')throw new ApiError(503,'Data jejak audit belum lengkap.');
 return v;
}
export async function readAudit(search:string,signal:AbortSignal,scope?:string):Promise<AuditPageData>{
 let response:Response;
 try{response=await fetch('/timbangan/api/v1/audit'+search,{credentials:'same-origin',cache:'no-store',redirect:'error',signal,headers:{Accept:'application/json',...(scope?{'X-TeraFlow-Scope':scope}:{})}});}
 catch(error){if(signal.aborted||(error!==null&&typeof error==='object'&&'name'in error&&error.name==='AbortError'))throw error;throw new ApiError(503,'Jejak audit belum dapat dibaca. Coba lagi.');}
 if(!response.ok)throw new ApiError(response.status,[401,403,409].includes(response.status)?'Sesi atau izin berubah. Periksa sesi.':'Jejak audit belum dapat dibaca. Coba lagi.');
 if(!response.headers.get('content-type')?.includes('application/json'))throw new ApiError(503,'Respons jejak audit belum tersedia.');
 const body=await response.text();if(body.length>4194304)throw new ApiError(503,'Respons jejak audit terlalu besar. Gunakan tampilan lama.');
 let data:unknown;try{data=JSON.parse(body);}catch{throw new ApiError(503,'Respons jejak audit belum tersedia.');}
 signal.throwIfAborted();return decodeAudit(data,scope);
}
