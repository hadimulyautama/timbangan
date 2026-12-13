import type {components} from './beranda-generated';
import {ApiError} from './antrean';
export type Home=components['schemas']['Home'];
export type HomeTicket=components['schemas']['Ticket'];
const cardKeys=['masuk','jasa','partai','pengiriman','transfer','retur','bebas'];
const local=(s:unknown)=>typeof s==='string'&&/^\/timbangan\/[A-Za-z0-9_/?=&%.-]*$/.test(s)&&!s.includes('..');
const text=(s:unknown)=>typeof s==='string';
export async function readHome(signal:AbortSignal,scope?:string):Promise<Home>{
 let r:Response;
 try{r=await fetch('/timbangan/api/v1/beranda',{signal,credentials:'same-origin',cache:'no-store',redirect:'error',headers:{Accept:'application/json',...(scope?{'X-TeraFlow-Scope':scope}:{})}});}
 catch(error){if(signal.aborted)throw error;throw new ApiError(503,'Beranda belum dapat dibaca. Coba lagi.');}
 if(!r.ok)throw new ApiError(r.status,[401,403,409].includes(r.status)?'Sesi berubah. Periksa sesi sebelum melanjutkan.':'Beranda belum dapat dibaca. Coba lagi.');
 if(!r.headers.get('content-type')?.includes('application/json'))throw new ApiError(503,'Respons Beranda belum tersedia.');
 const raw=await r.text();if(raw.length>262144)throw new ApiError(503,'Respons Beranda terlalu besar.');
 let h:Home;try{h=JSON.parse(raw);}catch{throw new ApiError(503,'Respons Beranda belum tersedia.');}
 if(!h||h.contract!==1||!text(h.scope)||!h.scope||(scope&&scope!==h.scope))throw new ApiError(409,'Sesi berubah. Muat ulang Beranda.');
 const ticket=(t:HomeTicket)=>t&&Number.isSafeInteger(t.id)&&t.id>0&&local(t.href)&&[t.title,t.party,t.code,t.emphasis,t.action].every(text)&&Array.isArray(t.tags)&&t.tags.length<=2&&t.tags.every(v=>v&&text(v.label)&&['netral','aman','hati','bahaya'].includes(v.tone))&&Array.isArray(t.lines)&&t.lines.length<=3&&t.lines.every(text);
 if(![h.akun,h.nama,h.peran,h.zona,h.versi,h.perangkat,h.hari].every(text)||!Array.isArray(h.navigasi)||h.navigasi.length>5||h.navigasi.some(n=>!n||!local(n.href)||!text(n.label))||!Array.isArray(h.cards)||h.cards.length>7||new Set(h.cards.map(c=>c?.key)).size!==h.cards.length||h.cards.some(c=>!c||!cardKeys.includes(c.key)||![c.label,c.description].every(text)||!Array.isArray(c.options)||!c.options.length||c.options.some(o=>!o||!local(o.href)||![o.label,o.rule].every(text)))||!h.counts||![h.counts.truk,h.counts.partai].every(n=>Number.isSafeInteger(n)&&n>=0)||!h.waiting||!Array.isArray(h.waiting.truk)||h.waiting.truk.length>2||!Array.isArray(h.waiting.partai)||h.waiting.partai.length>1||!Array.isArray(h.recent)||h.recent.length>8||[...h.waiting.truk,...h.waiting.partai,...h.recent].some(t=>!ticket(t)))throw new ApiError(503,'Data Beranda belum lengkap.');
 return h;
}
