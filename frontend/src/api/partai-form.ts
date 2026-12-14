import {ApiError,read,type Context} from './antrean';
import type {components} from './partai-form-generated';
export type Answer=Context&components['schemas']['Answer'];
export async function readPartai(value:string,continuing:boolean,signal:AbortSignal):Promise<Answer>{
 const params=new URLSearchParams(location.search),back=params.get('kembali');
 const response=await fetch('/timbangan/api/v1/partai-form/'+(continuing?'lanjut/':'baru/')+encodeURIComponent(value)+(back?'?'+new URLSearchParams({kembali:back}):''),{signal,credentials:'same-origin',cache:'no-store',redirect:'error',headers:{Accept:'application/json'}});
 if(!response.ok)throw new ApiError(response.status,[401,403,409].includes(response.status)?'Sesi berubah. Periksa sesi sebelum melanjutkan.':'Formulir partai belum tersedia. Coba lagi.');
 if(!response.headers.get('content-type')?.includes('application/json'))throw new ApiError(503,'Respons formulir belum tersedia.');
 const text=await response.text();if(text.length>4*1024*1024)throw new ApiError(503,'Respons formulir terlalu besar.');
 const data=JSON.parse(text) as Answer;
 if(data.contract!==1||!data.scope||!data.akun||!Array.isArray(data.navigasi))throw new ApiError(503,'Data sesi belum lengkap.');
 if(data.redirect){if(!/^\/timbangan\/(partai\/\d+|transaksi\/\d+|tiket)(\?|$)/.test(data.redirect))throw new ApiError(503,'Tujuan halaman tidak sah.');}
 else{const f=data.formulir,t=f?.ticket;const action='/timbangan/partai/'+(continuing?value:value+'/baru');
 if(!f||f.action!==action||typeof f.nama!=='string'||!/^[-0-9A-Za-z]+$/.test(f.kunci)||!Array.isArray(f.pihak)||!f.back_href.startsWith('/timbangan/')||(continuing?(!t||String(t.id)!==value||!Array.isArray(t.langkah)||t.langkah.some(p=>p.hapus_action!==null&&p.hapus_action!=='/timbangan/partai/'+value+'/hapus')):t!==null))throw new ApiError(503,'Formulir partai tidak sesuai.');
 }
 const current=await read<Context>('konteks',signal);if(current.scope!==data.scope)throw new ApiError(409,'Sesi berubah. Muat ulang formulir.');
 return data;
}
