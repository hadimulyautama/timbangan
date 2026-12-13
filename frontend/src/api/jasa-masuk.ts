import {ApiError,read,type Context} from './antrean';
import type {components} from './jasa-masuk-generated';
export type FormModel=components['schemas']['Form'];
export type Inbound=Context&components['schemas']['Answer'];
export async function readJasa(kind:string,signal:AbortSignal):Promise<Inbound>{
 const path='formulir/'+encodeURIComponent(kind);
 const r=await fetch('/timbangan/api/v1/jasa-masuk/'+path,{signal,credentials:'same-origin',cache:'no-store',redirect:'error',headers:{Accept:'application/json'}});
 if(!r.ok)throw new ApiError(r.status,[401,403,409].includes(r.status)?'Sesi berubah. Periksa sesi sebelum melanjutkan.':'Halaman Barang Masuk Jasa belum tersedia. Coba lagi.');
 if(!r.headers.get('content-type')?.includes('application/json'))throw new ApiError(503,'Respons Barang Masuk Jasa belum tersedia.');
 const text=await r.text();if(text.length>4*1024*1024)throw new ApiError(503,'Respons formulir terlalu besar.');
 const d=JSON.parse(text) as Inbound;
 if(d.contract!==1||!d.scope||!d.akun||!Array.isArray(d.navigasi))throw new ApiError(503,'Data sesi belum lengkap.');
 if(kind){const f=d.formulir;if(!f||f.jasa!==true||!Array.isArray(f.pesanan)||f.jenis_kode!==kind||f.arah!=='MASUK'||!Array.isArray(f.pihak)||!Array.isArray(f.kendaraan)||!Array.isArray(f.sopir)||!/^[-0-9A-Za-z]+$/.test(f.kunci))throw new ApiError(503,'Formulir Barang Masuk Jasa tidak sesuai.');}
 else if(!Array.isArray(d.pilihan)||d.pilihan.some(p=>!p||typeof p.kode!=='string'||typeof p.nama!=='string'))throw new ApiError(503,'Pilihan komoditas tidak sesuai.');
 const current=await read<Context>('konteks',signal);if(current.scope!==d.scope)throw new ApiError(409,'Sesi berubah. Muat ulang formulir.');
 return d;
}
