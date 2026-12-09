import type {components} from './detail-v3-generated';
import type {components as ShippingComponents} from './detail-pengiriman-generated';
import {ApiError} from './antrean';
export type Detail=components['schemas']['Detail']|ShippingComponents['schemas']['Detail'];
export type Ticket=components['schemas']['Ticket']|ShippingComponents['schemas']['Ticket'];
export function nativeAddress(){const u=new URL(location.href);u.searchParams.set('mode','native');return u.pathname+u.search;}
export async function readDetail(id:string,back:string,signal:AbortSignal,scope:string):Promise<Detail>{
 const q=new URLSearchParams({id,kembali:back});
 let r:Response;
 try{r=await fetch('/timbangan/api/v3/detail?'+q,{signal,credentials:'same-origin',cache:'no-store',redirect:'error',headers:{Accept:'application/json','X-TeraFlow-Scope':scope}});}
 catch(error){if(error&&typeof error==='object'&&'name' in error&&error.name==='AbortError')throw error;throw new ApiError(503,'Tidak terhubung. Periksa koneksi, lalu coba lagi.');}
 if(!r.ok){let message='Rincian belum dapat dibaca. Coba lagi.';try{message=(await r.json()).message||message;}catch{}throw new ApiError(r.status,message);}
 if(!r.headers.get('content-type')?.includes('application/json'))throw new ApiError(503,'Respons rincian belum tersedia.');
 let data:components['schemas']['Detail'];try{data=await r.json();}catch{throw new ApiError(503,'Respons rincian belum tersedia.');}
 if(data.contract!==3)throw new ApiError(503,'Versi rincian berbeda. Muat ulang halaman.');
 if(data.scope!==scope)throw new ApiError(409,'Sesi berubah. Muat ulang rincian.');
 if(data.state==='native'){
  // V3 stays compatible; only unsupported detail asks the narrow new reader.
  // An old backend during rollback has no route and keeps the whole Native page.
  let next:Response;
  try{next=await fetch('/timbangan/api/v1/detail-pengiriman?'+q,{signal,credentials:'same-origin',cache:'no-store',redirect:'error',headers:{Accept:'application/json','X-TeraFlow-Scope':scope}});}
  catch(error){if(error&&typeof error==='object'&&'name' in error&&error.name==='AbortError')throw error;throw new ApiError(503,'Tidak terhubung. Periksa koneksi, lalu coba lagi.');}
  if(next.status===404){let problem:{code?:string}={};try{problem=await next.json();}catch{}if(problem.code!=='NOT_FOUND')return data;throw new ApiError(404,'Tiket tidak ditemukan.');}
  if(!next.ok){let message='Rincian pengiriman belum dapat dibaca.';try{message=(await next.json()).message||message;}catch{}throw new ApiError(next.status,message);}
  if(!next.headers.get('content-type')?.includes('application/json'))throw new ApiError(503,'Respons pengiriman belum tersedia.');
  let shipping:ShippingComponents['schemas']['Detail'];try{shipping=await next.json();}catch{throw new ApiError(503,'Respons pengiriman belum tersedia.');}
  if(shipping.contract!==1)throw new ApiError(503,'Versi pengiriman berbeda. Muat ulang halaman.');
  if(shipping.scope!==scope)throw new ApiError(409,'Sesi berubah. Muat ulang rincian.');
  return shipping;
 }
 return data;
}
