import {ApiError} from './antrean';
import type {components} from './pengaturan-generated';
export type Catalog=components['schemas']['Catalog'];
const codes=['akun','printer','aturan','pihak','pengguna','sistem'];
export async function readCatalog(signal:AbortSignal,scope?:string):Promise<Catalog>{
 let response:Response;
 try{response=await fetch('/timbangan/api/v1/pengaturan/katalog',{credentials:'same-origin',cache:'no-store',redirect:'error',signal,headers:{Accept:'application/json',...(scope?{'X-TeraFlow-Scope':scope}:{})}});}
 catch(error){if(signal.aborted||(error!==null&&typeof error==='object'&&'name' in error&&error.name==='AbortError'))throw error;throw new ApiError(503,'Pengaturan belum dapat dibaca. Coba lagi.');}
 if(!response.ok)throw new ApiError(response.status,[401,403,409].includes(response.status)?'Sesi berubah. Masuk kembali.':'Pengaturan belum dapat dibaca. Coba lagi.');
 if(!response.headers.get('content-type')?.includes('application/json'))throw new ApiError(503,'Respons pengaturan belum tersedia.');
 const body=await response.text();if(body.length>32768)throw new ApiError(503,'Respons pengaturan terlalu besar.');
 let value:Catalog;try{value=JSON.parse(body);}catch{throw new ApiError(503,'Respons pengaturan belum tersedia.');}
 const text=(v:unknown)=>typeof v==='string';
 if(!value||value.contract!==1||!text(value.scope)||!value.scope||(scope&&scope!==value.scope))throw new ApiError(409,'Sesi berubah. Muat ulang pengaturan.');
 if(!['akun','nama','peran','zona','versi','perangkat'].every(k=>text(value[k as keyof Catalog]))||!Array.isArray(value.navigasi)||value.navigasi.some(n=>!n||!text(n.href)||!n.href.startsWith('/timbangan/')||!text(n.label))||!Array.isArray(value.kategori)||value.kategori.length>6||value.kategori.some(k=>!k||!codes.includes(k.kode)||!text(k.nama)||!text(k.ket))||new Set(value.kategori.map(k=>k.kode)).size!==value.kategori.length||!(value.skema===null||(value.skema&&text(value.skema.keadaan)&&(value.skema.revisi===null||text(value.skema.revisi))&&(value.skema.head===null||text(value.skema.head)))))throw new ApiError(503,'Data pengaturan belum lengkap.');
 return value;
}
