import {ApiError,read,type Context} from './antrean';
import type {components} from './transfer-ui-generated';
export type TransferUI=components['schemas']['Form']['transfer'];
export type Answer=Context&components['schemas']['Answer'];
export async function readTransfer(kind:string|undefined,signal:AbortSignal):Promise<Answer>{
 const path=kind?'formulir/'+encodeURIComponent(kind):'pilihan';
 const r=await fetch('/timbangan/api/v1/transfer-ui/'+path,{signal,credentials:'same-origin',cache:'no-store',redirect:'error',headers:{Accept:'application/json'}});
 if(!r.ok)throw new ApiError(r.status,[401,403,409].includes(r.status)?'Sesi berubah. Periksa sesi sebelum melanjutkan.':'Halaman Transfer Internal belum tersedia. Coba lagi.');
 if(!r.headers.get('content-type')?.includes('application/json'))throw new ApiError(503,'Respons Transfer Internal belum tersedia.');
 const text=await r.text();if(text.length>4*1024*1024)throw new ApiError(503,'Respons formulir terlalu besar.');
 const d=JSON.parse(text) as Answer;
 if(d.contract!==1||!d.scope||!d.akun||!Array.isArray(d.navigasi))throw new ApiError(503,'Data sesi belum lengkap.');
 if(kind){const f=d.formulir,u=f?.transfer;if(!f||f.jenis_kode!==kind||f.arah!=='TRANSFER'||!Array.isArray(f.pihak)||!Array.isArray(f.kendaraan)||!Array.isArray(f.sopir)||!/^[-0-9A-Za-z]+$/.test(f.kunci)||!u||typeof u.nopol_wajib!=='boolean'||typeof u.tidak_lengkap!=='boolean'||![u.asal,u.tujuan].every(v=>Array.isArray(v)&&v.every(o=>typeof o.nilai==='string'&&typeof o.nama==='string')))throw new ApiError(503,'Formulir Transfer Internal tidak sesuai.');}
 else if(!Array.isArray(d.pilihan)||d.pilihan.some(p=>!p||typeof p.kode!=='string'||typeof p.nama!=='string'))throw new ApiError(503,'Pilihan komoditas tidak sesuai.');
 const current=await read<Context>('konteks',signal);if(current.scope!==d.scope)throw new ApiError(409,'Sesi berubah. Muat ulang formulir.');
 return d;
}
