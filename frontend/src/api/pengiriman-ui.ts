import {ApiError,read,type Context} from './antrean';
import type {components} from './pengiriman-ui-generated';
export type ShippingForm=Context&components['schemas']['Answer'];
export function nativeShippingAddress(){const u=new URL(location.href);u.searchParams.set('mode','native');return u.pathname+u.search+u.hash;}
export async function readShippingForm(signal:AbortSignal):Promise<ShippingForm>{
 const r=await fetch('/timbangan/api/v1/pengiriman-ui/formulir',{signal,credentials:'same-origin',cache:'no-store',redirect:'error',headers:{Accept:'application/json'}});
 if(!r.ok)throw new ApiError(r.status,[401,403,409].includes(r.status)?'Sesi berubah. Periksa sesi sebelum melanjutkan.':'Formulir pengiriman belum tersedia. Coba lagi.');
 if(!r.headers.get('content-type')?.includes('application/json'))throw new ApiError(503,'Respons formulir belum tersedia.');
 const raw=await r.text();if(raw.length>4*1024*1024)throw new ApiError(503,'Respons formulir terlalu besar.');const d=JSON.parse(raw)as ShippingForm;
 if(d.contract!==1||!d.scope||!d.akun||!Array.isArray(d.navigasi)||d.formulir?.jenis_kode!=='PENGIRIMAN'||d.formulir.arah!=='KELUAR'||!Array.isArray(d.formulir.kendaraan)||!Array.isArray(d.formulir.sopir))throw new ApiError(503,'Formulir pengiriman tidak sesuai.');
 const current=await read<Context>('konteks',signal);if(current.scope!==d.scope)throw new ApiError(409,'Sesi berubah. Muat ulang formulir.');return d;
}
