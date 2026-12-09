import type {components} from './detail-v2-generated';
import {ApiError} from './antrean';
export type Detail=components['schemas']['Detail'];
export type Ticket=components['schemas']['Ticket'];
export function nativeAddress(){const u=new URL(location.href);u.searchParams.set('mode','native');return u.pathname+u.search;}
export async function readDetail(id:string,back:string,signal:AbortSignal,scope:string):Promise<Detail>{
 const q=new URLSearchParams({id,kembali:back});
 let r:Response;
 try{r=await fetch('/timbangan/api/v2/detail?'+q,{signal,credentials:'same-origin',cache:'no-store',redirect:'error',headers:{Accept:'application/json','X-TeraFlow-Scope':scope}});}
 catch(error){if(error&&typeof error==='object'&&'name' in error&&error.name==='AbortError')throw error;throw new ApiError(503,'Tidak terhubung. Periksa koneksi, lalu coba lagi.');}
 if(!r.ok){let message='Rincian belum dapat dibaca. Coba lagi.';try{message=(await r.json()).message||message;}catch{}throw new ApiError(r.status,message);}
 if(!r.headers.get('content-type')?.includes('application/json'))throw new ApiError(503,'Respons rincian belum tersedia.');
 let data:Detail;try{data=await r.json();}catch{throw new ApiError(503,'Respons rincian belum tersedia.');}
 if(data.contract!==2)throw new ApiError(503,'Versi rincian berbeda. Muat ulang halaman.');
 if(data.scope!==scope)throw new ApiError(409,'Sesi berubah. Muat ulang rincian.');
 return data;
}
