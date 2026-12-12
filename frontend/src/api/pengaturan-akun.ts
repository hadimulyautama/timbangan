import {ApiError} from './antrean';
import type {components} from './pengaturan-akun-generated';
export type OwnAccount=components['schemas']['Account'];
const unavailable=()=>new ApiError(503,'Akun belum dapat dibaca. Coba lagi.');
export async function readOwnAccount(signal:AbortSignal,scope?:string):Promise<OwnAccount>{
 let response:Response;
 try{response=await fetch('/timbangan/api/v1/pengaturan/akun',{credentials:'same-origin',cache:'no-store',redirect:'error',signal,headers:{Accept:'application/json',...(scope?{'X-TeraFlow-Scope':scope}:{})}});}
 catch(error){if(signal.aborted||(error!==null&&typeof error==='object'&&'name'in error&&error.name==='AbortError'))throw error;throw unavailable();}
 if(!response.ok)throw new ApiError(response.status,[401,403,409].includes(response.status)?'Sesi berubah. Muat ulang akun.':'Akun belum dapat dibaca. Coba lagi.');
 if(!response.headers.get('content-type')?.includes('application/json'))throw unavailable();
 const text=await response.text();signal.throwIfAborted();if(text.length>32768)throw unavailable();
 let v:OwnAccount;try{v=JSON.parse(text);}catch{throw unavailable();}
 const string=(x:unknown)=>typeof x==='string';
 if(!v||v.contract!==1||!string(v.scope)||!v.scope||(scope&&v.scope!==scope))throw new ApiError(409,'Sesi berubah. Muat ulang akun.');
 const keys=['contract','scope','akun','nama','peran','zona','versi','navigasi','perangkat','skema','profil'];
 if(Object.keys(v).length!==keys.length||!keys.every(k=>Object.hasOwn(v,k))||!['akun','nama','peran','zona','versi','perangkat'].every(k=>string(v[k as keyof OwnAccount]))||!Array.isArray(v.navigasi)||v.navigasi.some(n=>!n||!string(n.href)||!n.href.startsWith('/timbangan/')||!string(n.label)))throw unavailable();
 const p=v.profil;const pk=['akun','nama','username','role','peran','tertaut','profil_bisa_diubah','perangkat_kode','terakhir_login','terakhir_login_tampil'];
 if(!p||Object.keys(p).length!==pk.length||!pk.every(k=>Object.hasOwn(p,k))||!['akun','nama','username','role','peran','terakhir_login_tampil'].every(k=>string(p[k as keyof typeof p]))||p.akun!==v.akun||p.nama!==v.nama||p.peran!==v.peran||!['PETUGAS','ADMIN','SUPERADMIN'].includes(p.role)||typeof p.tertaut!=='boolean'||typeof p.profil_bisa_diubah!=='boolean'||p.profil_bisa_diubah!==!p.tertaut||!(p.perangkat_kode===null||string(p.perangkat_kode))||!(p.terakhir_login===null||(string(p.terakhir_login)&&Number.isFinite(Date.parse(p.terakhir_login)))))throw unavailable();
 if(!(v.skema===null||(v.skema&&string(v.skema.keadaan)&&(v.skema.revisi===null||string(v.skema.revisi))&&(v.skema.head===null||string(v.skema.head)))))throw unavailable();
 return v;
}
