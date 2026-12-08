import type {components} from './api.generated';
export type Context=components['schemas']['Context'];
export type Page=components['schemas']['Page'];
export type Ticket=components['schemas']['Ticket'];
export class ApiError extends Error {constructor(public status:number,message:string){super(message);}}
export async function read<T>(path:string,signal:AbortSignal,scope?:string):Promise<T>{
 let res:Response;try{res=await fetch('/timbangan/api/v1/antrean/'+path,{credentials:'same-origin',cache:'no-store',redirect:'error',signal,
 headers:{Accept:'application/json',...(scope?{'X-TeraFlow-Scope':scope}:{})}});}catch(error){if(error instanceof Error&&error.name==='AbortError')throw error;throw new ApiError(503,'Tidak terhubung. Periksa koneksi, lalu coba lagi.');}
 if(!res.ok){let text='Daftar belum dapat dimuat. Coba lagi.';try{text=(await res.json()).message||text;}catch{}throw new ApiError(res.status,text);}
 if(!res.headers.get('content-type')?.includes('application/json'))throw new ApiError(503,'Respons belum tersedia. Coba lagi.');
 return res.json();
}
export type Filters={q:string;size:10|20|50|100;page:number;position:number};
export function filters(p:URLSearchParams):Filters {
 const size=Number(p.get('batas')||20);const n=Number(p.get('halaman')||1);const pos=Number(p.get('posisi')||0);
 return {q:(p.get('q')||'').trim().slice(0,200),size:([10,20,50,100].includes(size)?size:20) as Filters['size'],page:Number.isInteger(n)&&n>0&&n<=2147483647?n:1,position:Number.isInteger(pos)&&pos>0?pos:0};
}
export function query(f:Filters,page=f.page){const q=new URLSearchParams({tab:'partai',q:f.q,batas:String(f.size),halaman:String(page)});return q;}
export function returnAddress(t:Ticket,f:Filters,page:number){const q=query(f,page);q.set('posisi',String(t.id));return '/timbangan/tiket?'+q;}
export function detail(t:Ticket,f:Filters,page:number){return '/timbangan/partai/'+t.id+'?kembali='+encodeURIComponent(returnAddress(t,f,page));}
export function rememberReturn(t:Ticket,f:Filters,page:number){history.replaceState(history.state,'',returnAddress(t,f,page));}
export function kg(value:string):string {
 // Display only: retain the raw decimal wire value, round cents without float.
 const m=/^(-?)(\d+)(?:\.(\d+))?$/.exec(value);if(!m)return '—';
 const decimals=(m[3]||'').padEnd(3,'0');let cents=BigInt(m[2])*100n+BigInt(decimals.slice(0,2));
 if(decimals[2]>='5')cents++;
 return (m[1]&&cents?'-':'')+(cents/100n).toLocaleString('id-ID')+','+(cents%100n).toString().padStart(2,'0')+' kg';
}
export function unique(pages:Page[]){const seen=new Set<number>();return pages.flatMap(p=>p.baris.filter(t=>{if(seen.has(t.id))return false;seen.add(t.id);return true;}).map(t=>({ticket:t,page:p.halaman})));}
