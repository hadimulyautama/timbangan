import {ApiError,read,type Context} from './antrean';
import type {components} from './timbang-kedua-generated';
export type SecondForm=components['schemas']['Form'];
export type Second=Context&components['schemas']['Answer'];
export type Preview=components['schemas']['Preview'];
export function nativeAddress(){const u=new URL(location.href);u.searchParams.set('mode','native');return u.pathname+u.search+u.hash;}
export async function readSecond(ident:string,signal:AbortSignal):Promise<Second>{
 if(!/^[1-9][0-9]*$/.test(ident))throw new ApiError(404,'Tiket tidak ditemukan.');
 const r=await fetch('/timbangan/api/v1/timbang-kedua/'+encodeURIComponent(ident)+location.search,{signal,credentials:'same-origin',cache:'no-store',redirect:'error',headers:{Accept:'application/json'}});
 if(!r.ok)throw new ApiError(r.status,[401,403,409].includes(r.status)?'Sesi berubah. Periksa sesi sebelum melanjutkan.':'Formulir belum tersedia. Coba lagi atau buka tampilan lama.');
 if(!r.headers.get('content-type')?.includes('application/json'))throw new ApiError(503,'Respons formulir belum tersedia.');
 const text=await r.text();if(text.length>262144)throw new ApiError(503,'Respons formulir terlalu besar.');
 const d=JSON.parse(text) as Second;
 if(d.contract!==1||!d.scope||!d.akun||!Array.isArray(d.navigasi))throw new ApiError(503,'Data sesi belum lengkap.');
 const safe=(s:unknown)=>typeof s==='string'&&s.startsWith('/timbangan/')&&!/[\\\r\n]/.test(s)&&!s.includes('..');
 if(d.redirect){if(!safe(d.redirect))throw new ApiError(503,'Tujuan formulir tidak sesuai.');}
 else{const f=d.formulir;if(!f||typeof f.jasa!=='boolean'||!['MASUK','BEBAS','TRANSFER','RETUR_MASUK','RETUR_KELUAR'].includes(f.arah)||['BEBAS','TRANSFER','RETUR_MASUK','RETUR_KELUAR'].includes(f.arah)&&f.jasa||f.arah==='TRANSFER'&&(!f.transfer||!['asal','tujuan'].every(k=>typeof f.transfer?.[k as 'asal'|'tujuan']==='string'&&!!f.transfer[k as 'asal'|'tujuan'].trim()))||f.arah!=='TRANSFER'&&f.transfer!==undefined||String(f.id)!==ident||f.action!=='/timbangan/tiket/'+ident||f.preview!==f.action+'/pratinjau'||f.batal_action!=='/timbangan/transaksi/'+ident+'/batal'||f.tutup_action!==f.action+'/tutup'||!safe(f.back_href)||f.koreksi_href!==null&&f.koreksi_href!=='/timbangan/transaksi/'+ident+'/koreksi'||!/^[-0-9A-Za-z]+$/.test(f.kunci)||!f.values||Object.values(f.values).some(x=>typeof x!=='string'))throw new ApiError(503,'Formulir tidak sesuai.');}
 const current=await read<Context>('konteks',signal);if(current.scope!==d.scope)throw new ApiError(409,'Sesi berubah. Muat ulang formulir.');
 return d;
}
