import {ApiError} from './antrean';
import type {components} from './pengaturan-operasional-generated';
export type OperationalSettings=components['schemas']['OperationalSettings'];
export const operationalKeys=['kapasitas_jembatan_kg','kelipatan_tera_kg','kapasitas_timbangan_kecil_kg','jam_kunci_otomatis','jam_tiket_menganggur','jam_mundur_maksimum','maks_foto_mb'] as const;
const obj=(v:unknown):v is Record<string,unknown>=>v!==null&&typeof v==='object'&&!Array.isArray(v);
const exact=(v:unknown,keys:string[])=>obj(v)&&Object.keys(v).length===keys.length&&keys.every(k=>Object.hasOwn(v,k));
const text=(v:unknown)=>typeof v==='string';
export function decodeOperational(value:unknown,scope?:string):OperationalSettings{
 const v=value as OperationalSettings;
 if(!obj(v)||v.contract!==1||!text(v.scope)||!v.scope||(scope&&v.scope!==scope))throw new ApiError(409,'Sesi berubah. Muat ulang pengaturan.');
 if(!exact(v,['contract','scope','akun','nama','peran','zona','versi','perangkat','navigasi','boleh_ubah','parameter','catatan'])||!['akun','nama','peran','zona','versi','perangkat','catatan'].every(k=>text(v[k as keyof OperationalSettings]))||!Array.isArray(v.navigasi)||v.navigasi.some(n=>!exact(n,['href','label'])||!text(n.href)||!n.href.startsWith('/timbangan/')||!text(n.label))||typeof v.boleh_ubah!=='boolean'||!Array.isArray(v.parameter)||v.parameter.length!==operationalKeys.length||v.parameter.some((p,i)=>!exact(p,['kunci','nama','satuan','arti','env','asal','nilai','angka','bawaan','batas','boleh_reset'])||p.kunci!==operationalKeys[i]||!['nama','satuan','arti','env','nilai'].every(k=>text(p[k as keyof typeof p]))||!['data','environment'].includes(p.asal)||p.boleh_reset!==(v.boleh_ubah&&p.asal==='data')||!['angka','bawaan','batas'].every(k=>v.boleh_ubah?text(p[k as keyof typeof p]):p[k as keyof typeof p]===null)))throw new ApiError(503,'Data operasional belum lengkap.');
 return v;
}
export async function readOperational(signal:AbortSignal,scope?:string):Promise<OperationalSettings>{
 let r:Response;try{r=await fetch('/timbangan/api/v1/pengaturan/operasional',{credentials:'same-origin',cache:'no-store',redirect:'error',signal,headers:{Accept:'application/json',...(scope?{'X-TeraFlow-Scope':scope}:{})}});}catch(e){if(signal.aborted||(e instanceof Error&&e.name==='AbortError'))throw e;throw new ApiError(503,'Parameter operasional belum dapat dibaca. Coba lagi.');}
 if(!r.ok)throw new ApiError(r.status,[401,403,409].includes(r.status)?'Sesi atau izin berubah. Periksa sesi.':'Parameter operasional belum dapat dibaca. Coba lagi.');
 if(!r.headers.get('content-type')?.includes('application/json'))throw new ApiError(503,'Respons operasional belum tersedia.');
 const raw=await r.text();signal.throwIfAborted();if(raw.length>32768)throw new ApiError(503,'Respons operasional terlalu besar.');
 let v:unknown;try{v=JSON.parse(raw);}catch{throw new ApiError(503,'Respons operasional belum tersedia.');}return decodeOperational(v,scope);
}
/** Padanan blur data-berat Native; tidak menghitung atau memvalidasi nilai resmi. */
export function normalizeOperationalNumber(value:string){
 let s=String(value||'').replace(/\s/g,'');
 if(s.includes(','))s=s.replace(/\./g,'').replace(',','.');
 else if(s.split('.').length>2)s=s.replace(/\./g,'');
 else if(s.split('.').length===2){const a=s.split('.');if(a[1].length===3&&a[0].replace(/^[-+]/,'').replace(/^0+/,'')!=='')s=s.replace('.','');}
 return s!==''&&!Number.isNaN(Number(s))?s:value;
}
