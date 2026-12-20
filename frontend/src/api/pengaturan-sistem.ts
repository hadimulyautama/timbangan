import {ApiError} from './antrean';
import type {components} from './pengaturan-sistem-generated';
export type SystemSettings=components['schemas']['SystemSettings'];
export async function readSystem(signal:AbortSignal,scope?:string):Promise<SystemSettings>{
 let response:Response;
 try{response=await fetch('/timbangan/api/v1/pengaturan/sistem',{credentials:'same-origin',cache:'no-store',redirect:'error',signal,headers:{Accept:'application/json',...(scope?{'X-TeraFlow-Scope':scope}:{})}});}
 catch(error){if(signal.aborted||(error!==null&&typeof error==='object'&&'name' in error&&error.name==='AbortError'))throw error;throw new ApiError(503,'Sistem belum dapat dibaca. Coba lagi.');}
 if(!response.ok)throw new ApiError(response.status,[401,403,409].includes(response.status)?'Sesi berubah. Masuk kembali.':'Sistem belum dapat dibaca. Coba lagi.');
 if(!response.headers.get('content-type')?.includes('application/json'))throw new ApiError(503,'Respons sistem belum tersedia.');
 const body=await response.text();if(body.length>32768)throw new ApiError(503,'Respons sistem terlalu besar.');
 let v:SystemSettings;try{v=JSON.parse(body);}catch{throw new ApiError(503,'Respons sistem belum tersedia.');}
 const obj=(x:unknown):x is Record<string,unknown>=>x!==null&&typeof x==='object'&&!Array.isArray(x);
 const text=(x:unknown)=>typeof x==='string',nullable=(x:unknown)=>x===null||text(x);
 const exact=(x:unknown,keys:string[])=>obj(x)&&Object.keys(x).length===keys.length&&keys.every(k=>Object.hasOwn(x,k));
 const parameters=(x:unknown,max:number)=>Array.isArray(x)&&x.length<=max&&x.every(p=>exact(p,['nama','nilai','env','arti'])&&Object.values(p).every(text));
 if(!v||v.contract!==1||!text(v.scope)||!v.scope||(scope&&v.scope!==scope))throw new ApiError(409,'Sesi berubah. Muat ulang pengaturan.');
 if(!exact(v,['contract','scope','akun','nama','peran','zona','versi','perangkat','navigasi','bukti','sesi','boleh_ubah_operasional','aplikasi','skema'])||!['akun','nama','peran','zona','versi','perangkat'].every(k=>text(v[k as keyof SystemSettings]))||!Array.isArray(v.navigasi)||v.navigasi.some(n=>!exact(n,['href','label'])||!text(n.href)||!n.href.startsWith('/timbangan/')||!text(n.label))||!parameters(v.bukti,5)||!(v.sesi===null||parameters(v.sesi,2))||typeof v.boleh_ubah_operasional!=='boolean'||!exact(v.aplikasi,['versi','komit','revisi'])||!text(v.aplikasi.versi)||v.aplikasi.versi!==v.versi||!nullable(v.aplikasi.komit)||!nullable(v.aplikasi.revisi)||!(v.skema===null||(exact(v.skema,['keadaan','revisi','head'])&&text(v.skema.keadaan)&&nullable(v.skema.revisi)&&nullable(v.skema.head)))||(v.skema===null&&v.sesi!==null)||(v.skema!==null&&v.sesi===null)||(v.boleh_ubah_operasional&&v.sesi===null))throw new ApiError(503,'Data sistem belum lengkap.');
 return v;
}
