import type {components as CustomerComponents} from './detail-retur-pelanggan-generated';
import type {components as SupplierComponents} from './detail-retur-supplier-generated';
import type {components as PkComponents} from './detail-transfer-pk-generated';
import type {components as CycleComponents} from './detail-pengiriman-siklus-generated';
import type {components as TransferComponents} from './detail-transfer-generated';
import type {components as IncomingComponents} from './barang-masuk-generated';
import type {components} from './detail-v3-generated';
import type {components as ShippingComponents} from './detail-pengiriman-generated';
import {ApiError} from './antrean';
export type LinkedPkTicket=PkComponents['schemas']['Ticket'];
export function isLinkedPk(t:Ticket):t is LinkedPkTicket{return 'linked_pk'in t;}
export type LinkedTicket=CycleComponents['schemas']['Ticket'];
export function isLinked(t:Ticket):t is LinkedTicket{return 'shipping_cycle'in t;}
export type CustomerReturnTicket=CustomerComponents['schemas']['Ticket'];
export function isCustomerReturn(t:Ticket):t is CustomerReturnTicket{return 'customer_return'in t;}
export type SupplierReturnTicket=SupplierComponents['schemas']['Ticket'];
export function isSupplierReturn(t:Ticket):t is SupplierReturnTicket{return 'supplier_return'in t;}
export type Detail=Omit<CustomerComponents['schemas']['Detail'],'contract'>&{contract:3}|Omit<SupplierComponents['schemas']['Detail'],'contract'>&{contract:3}|Omit<PkComponents['schemas']['Detail'],'contract'>&{contract:3}|Omit<CycleComponents['schemas']['Detail'],'contract'>&{contract:3}|components['schemas']['Detail']|ShippingComponents['schemas']['Detail']|Omit<TransferComponents['schemas']['Detail'],'contract'>&{contract:3};
export type Ticket=CustomerReturnTicket|SupplierReturnTicket|LinkedPkTicket|LinkedTicket|components['schemas']['Ticket']|ShippingComponents['schemas']['Ticket']|TransferComponents['schemas']['Ticket'];
export function isTransfer(t:Ticket):t is TransferComponents['schemas']['Ticket']{return 'transfer' in t&&typeof t.transfer==='object'&&t.transfer!==null;}
export function nativeAddress(){const u=new URL(location.href);u.searchParams.set('mode','native');return u.pathname+u.search;}
export async function readDetail(id:string,back:string,signal:AbortSignal,scope:string):Promise<Detail>{
 const q=new URLSearchParams({id,kembali:back});
 if(document.querySelector<HTMLMetaElement>('meta[name="teraflow-customer-return"]')?.content===id){
  let response:Response;
  try{response=await fetch('/timbangan/api/v1/detail-retur-pelanggan?'+q,{signal,credentials:'same-origin',cache:'no-store',redirect:'error',headers:{Accept:'application/json','X-TeraFlow-Scope':scope}});}
  catch(error){if(error instanceof DOMException&&error.name==='AbortError')throw error;throw new ApiError(503,'Rincian retur pelanggan belum terhubung. Coba lagi atau buka rincian lama.');}
  if(response.status===404){let problem:{code?:string}={};try{problem=await response.json();}catch{}if(problem.code!=='NOT_FOUND')return {contract:3,scope,state:'native',ticket:null,native_href:nativeAddress(),back_href:'/timbangan/transaksi',actions:[]};}
  if(!response.ok)throw new ApiError(response.status,response.status===409?'Sesi berubah. Muat ulang rincian.':'Rincian retur pelanggan belum dapat dibaca.');
  if(!response.headers.get('content-type')?.includes('application/json'))throw new ApiError(503,'Respons rincian retur pelanggan belum sah.');
  let data:CustomerComponents['schemas']['Detail'];try{data=await response.json();}catch{throw new ApiError(503,'Respons rincian retur pelanggan belum sah.');}
  if(!data||typeof data!=='object'||data.contract!==1||!['native','detail'].includes(data.state))throw new ApiError(503,'Kontrak rincian retur pelanggan berbeda.');
  if(data.scope!==scope)throw new ApiError(409,'Sesi berubah. Muat ulang rincian.');
  if(data.state==='detail'&&(!data.ticket||data.ticket.id!==Number(id)||data.ticket.arah!=='RETUR_MASUK'||!data.ticket.customer_return?.source||!['belum', 'menunggu_timbang', 'perlu_koreksi', 'tertahan', 'calon_manual', 'sesuai', 'diterima_otomatis', 'diterima_manual', 'diterima', 'dibatalkan', 'berubah', 'tiket_tidak_aktif', 'tidak_pasti', 'dibatasi'].includes(data.ticket.customer_return.source.status)))throw new ApiError(503,'Identitas rincian retur pelanggan berbeda.');
  return {...data,contract:3};
 }

 if(document.querySelector<HTMLMetaElement>('meta[name="teraflow-supplier-return"]')?.content===id){
  let response:Response;
  try{response=await fetch('/timbangan/api/v1/detail-retur-supplier?'+q,{signal,credentials:'same-origin',cache:'no-store',redirect:'error',headers:{Accept:'application/json','X-TeraFlow-Scope':scope}});}
  catch(error){if(error instanceof DOMException&&error.name==='AbortError')throw error;throw new ApiError(503,'Rincian retur pemasok belum terhubung. Coba lagi atau buka rincian lama.');}
  if(response.status===404){let problem:{code?:string}={};try{problem=await response.json();}catch{}if(problem.code!=='NOT_FOUND')return {contract:3,scope,state:'native',ticket:null,native_href:nativeAddress(),back_href:'/timbangan/transaksi',actions:[]};}
  if(!response.ok)throw new ApiError(response.status,response.status===409?'Sesi berubah. Muat ulang rincian.':'Rincian retur pemasok belum dapat dibaca.');
  if(!response.headers.get('content-type')?.includes('application/json'))throw new ApiError(503,'Respons rincian retur pemasok belum sah.');
  let data:SupplierComponents['schemas']['Detail'];try{data=await response.json();}catch{throw new ApiError(503,'Respons rincian retur pemasok belum sah.');}
  if(!data||typeof data!=='object'||data.contract!==1||!['native','detail'].includes(data.state))throw new ApiError(503,'Kontrak rincian retur pemasok berbeda.');
  if(data.scope!==scope)throw new ApiError(409,'Sesi berubah. Muat ulang rincian.');
  if(data.state==='detail'&&(!data.ticket||data.ticket.id!==Number(id)||data.ticket.arah!=='RETUR_KELUAR'||!data.ticket.supplier_return?.source||!['belum_terhubung','diajukan','dibatalkan','selesai_gudang','dibatasi','tidak_pasti'].includes(data.ticket.supplier_return.source.status)))throw new ApiError(503,'Identitas rincian retur pemasok berbeda.');
  return {...data,contract:3};
 }

 if(document.querySelector<HTMLMetaElement>('meta[name="teraflow-linked-pk"]')?.content===id){
  let response:Response;
  try{response=await fetch('/timbangan/api/v1/detail-transfer-pk?'+q,{signal,credentials:'same-origin',cache:'no-store',redirect:'error',headers:{Accept:'application/json','X-TeraFlow-Scope':scope}});}
  catch(error){if(error instanceof DOMException&&error.name==='AbortError')throw error;throw new ApiError(503,'Rincian perjalanan PK belum terhubung. Coba lagi atau buka rincian lama.');}
  if(!response.ok)throw new ApiError(response.status,response.status===409?'Sesi berubah. Muat ulang rincian.':'Rincian perjalanan PK belum dapat dibaca.');
  if(!response.headers.get('content-type')?.includes('application/json'))throw new ApiError(503,'Respons rincian perjalanan PK belum sah.');
  let data:PkComponents['schemas']['Detail'];try{data=await response.json();}catch{throw new ApiError(503,'Respons rincian perjalanan PK belum sah.');}
  if(!data||typeof data!=='object'||data.contract!==1||!['native','detail'].includes(data.state))throw new ApiError(503,'Kontrak rincian perjalanan PK berbeda.');
  if(data.scope!==scope)throw new ApiError(409,'Sesi berubah. Muat ulang rincian.');
  if(data.state==='detail'&&(!data.ticket||!data.ticket.linked_pk||data.ticket.id!==Number(id)||data.ticket.linked_pk.ticket_id!==Number(id)||!Number.isInteger(data.ticket.linked_pk.journey_id)||data.ticket.linked_pk.journey_id<=0||![null,'baru','tertunda','menunggu_admin','selesai'].includes(data.ticket.linked_pk.sync_status)))throw new ApiError(503,'Identitas rincian perjalanan PK berbeda.');
  return {...data,contract:3};
 }
 if(document.querySelector<HTMLMetaElement>('meta[name="teraflow-linked-shipping"]')?.content===id){
  let response:Response;
  try{response=await fetch('/timbangan/api/v1/detail-pengiriman-siklus?'+q,{signal,credentials:'same-origin',cache:'no-store',redirect:'error',headers:{Accept:'application/json','X-TeraFlow-Scope':scope}});}
  catch(error){if(error instanceof DOMException&&error.name==='AbortError')throw error;throw new ApiError(503,'Rincian siklus belum terhubung. Coba lagi atau buka rincian lama.');}
  if(!response.ok)throw new ApiError(response.status,response.status===409?'Sesi berubah. Muat ulang rincian.':'Rincian siklus belum dapat dibaca.');
  if(!response.headers.get('content-type')?.includes('application/json'))throw new ApiError(503,'Respons rincian siklus belum sah.');
  let data:CycleComponents['schemas']['Detail'];try{data=await response.json();}catch{throw new ApiError(503,'Respons rincian siklus belum sah.');}
  if(!data||typeof data!=='object'||data.contract!==1||!['native','detail'].includes(data.state))throw new ApiError(503,'Kontrak rincian siklus berbeda.');
  if(data.scope!==scope)throw new ApiError(409,'Sesi berubah. Muat ulang rincian.');
  if(data.state==='detail'&&(!data.ticket||!data.ticket.shipping_cycle||data.ticket.id!==Number(id)||data.ticket.shipping_cycle.ticket_id!==Number(id)||!['pending','preparing','confirmed','missing'].includes(data.ticket.shipping_cycle.ack)))throw new ApiError(503,'Identitas rincian siklus berbeda.');
  return {...data,contract:3};
 }

 let r:Response;
 try{r=await fetch('/timbangan/api/v3/detail?'+q,{signal,credentials:'same-origin',cache:'no-store',redirect:'error',headers:{Accept:'application/json','X-TeraFlow-Scope':scope}});}
 catch(error){if(error&&typeof error==='object'&&'name' in error&&error.name==='AbortError')throw error;throw new ApiError(503,'Tidak terhubung. Periksa koneksi, lalu coba lagi.');}
 if(!r.ok){let message='Rincian belum dapat dibaca. Coba lagi.';try{message=(await r.json()).message||message;}catch{}throw new ApiError(r.status,message);}
 if(!r.headers.get('content-type')?.includes('application/json'))throw new ApiError(503,'Respons rincian belum tersedia.');
 let data:components['schemas']['Detail'];try{data=await r.json();}catch{throw new ApiError(503,'Respons rincian belum tersedia.');}
 if(data.contract!==3)throw new ApiError(503,'Versi rincian berbeda. Muat ulang halaman.');
 if(data.scope!==scope)throw new ApiError(409,'Sesi berubah. Muat ulang rincian.');
 if(data.state==='native'){
  if(document.querySelector<HTMLMetaElement>('meta[name="teraflow-detail-transfer"]')?.content==='1'){
   const transferQuery=new URLSearchParams(q);if(!new URLSearchParams(location.search).has('kembali'))transferQuery.delete('kembali');
   const transfer=await fetch('/timbangan/api/v1/detail-transfer?'+transferQuery,{signal,credentials:'same-origin',cache:'no-store',redirect:'error',headers:{Accept:'application/json','X-TeraFlow-Scope':scope}});
   if(transfer.status!==404){
    if(!transfer.ok)throw new ApiError(transfer.status,'Rincian Transfer Internal belum tersedia. Coba lagi.');
    if(!transfer.headers.get('content-type')?.includes('application/json'))throw new ApiError(503,'Respons transfer belum tersedia.');
    const v:TransferComponents['schemas']['Detail']=await transfer.json();
    if(v.contract!==1)throw new ApiError(503,'Versi rincian transfer berbeda.');
    if(v.scope!==scope)throw new ApiError(409,'Sesi berubah. Muat ulang rincian.');
    if(v.state==='detail'&&v.ticket?.arah==='TRANSFER'&&v.ticket.transfer)return {...v,contract:3};
    if(v.state!=='native')throw new ApiError(503,'Rincian transfer belum lengkap.');
   }else{const problem=await transfer.json();if(problem.code==='NOT_FOUND')throw new ApiError(404,'Tiket tidak ditemukan.');}
  }
  if(document.querySelector<HTMLMetaElement>('meta[name="teraflow-inbound-ui"]')?.content==='1'){
   const incoming=await fetch('/timbangan/api/v1/barang-masuk/detail/'+encodeURIComponent(id)+'?'+new URLSearchParams({kembali:back,...Object.fromEntries([...new URLSearchParams(location.search)].filter(([k])=>['ok','err'].includes(k)))}),{signal,credentials:'same-origin',cache:'no-store',redirect:'error',headers:{Accept:'application/json','X-TeraFlow-Scope':scope}});
   if(incoming.ok){const v:IncomingComponents['schemas']['InitialDetail']=await incoming.json();if(v.contract!==1||v.scope!==scope)throw new ApiError(409,'Sesi berubah. Muat ulang rincian.');if(v.state==='detail'&&v.ticket?.arah==='MASUK'&&v.ticket.status_tiket==='TERBUKA')return {...v,contract:3};if(v.state==='native')return {...data,native_href:v.native_href};throw new ApiError(503,'Rincian Barang Masuk belum lengkap.');}
   if(incoming.status!==404)throw new ApiError(incoming.status,'Rincian Barang Masuk belum tersedia. Coba lagi.');
   const problem=await incoming.json();if(problem.code==='NOT_FOUND')throw new ApiError(404,'Tiket tidak ditemukan.');
  }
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
