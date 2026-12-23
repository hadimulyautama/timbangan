import {ApiError} from '../../api/antrean';
import type {AuditPageData} from '../../api/audit';
export const sizes=[10,20,50,100] as const;
export type Size=typeof sizes[number];
export const filters=['dari','sampai','aksi','oleh','cari'] as const;
export const last=(p:URLSearchParams,k:string)=>p.getAll(k).at(-1)||'';
export const positive=(v:string)=>Number.isSafeInteger(Number(v))&&Number(v)>0?Number(v):1;
export const size=(v:string):Size=>sizes.includes(Number(v) as Size)?Number(v) as Size:20;
export const preferenceKey=(scope:string)=>'tf.audit.size.v1:'+scope;
export function params(search:string,scope?:string){
 const p=new URLSearchParams(search),out=new URLSearchParams();
 let selected=last(p,'per_halaman');
 if(!p.has('per_halaman')&&scope)try{selected=localStorage.getItem(preferenceKey(scope))||'';}catch{/* Storage is optional. */}
 out.set('hal',String(positive(last(p,'hal'))));out.set('per_halaman',String(size(selected)));
 for(const k of filters)if(last(p,k))out.set(k,last(p,k));
 return out;
}
export function canonical(data:AuditPageData,page=data.halaman){
 const p=new URLSearchParams({hal:String(page),per_halaman:String(data.per_halaman)});
 for(const k of filters)if(data.filter[k])p.set(k,data.filter[k]);return p;
}
export function checkAppend(first:AuditPageData,previous:AuditPageData,next:AuditPageData,ids:Set<number>){
 if(next.scope!==first.scope||next.akun!==first.akun||next.versi!==first.versi||next.total!==first.total||next.per_halaman!==first.per_halaman||next.halaman!==previous.halaman+1||JSON.stringify(next.filter)!==JSON.stringify(first.filter)||!next.baris.length||next.baris.some(r=>ids.has(r.id)))throw new ApiError(409,'Daftar atau sesi berubah. Muat ulang jejak audit.');
}
