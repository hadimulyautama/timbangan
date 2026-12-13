/** Existing Native queue is the sole owner of drafts, leases, receipts and sends.
 * It captures this exact form once. Every form transition uses full navigation. */
type LegacyForm=HTMLFormElement&{_luringSiap?:boolean};
let bound:HTMLFormElement|undefined,opening:Promise<void>|undefined;
export function attachLegacyQueue(form:HTMLFormElement,actor:string,version:string):Promise<void>{
 if(bound&&bound!==form)return Promise.reject(new Error('Formulir sebelumnya masih terpasang. Buka tampilan lama untuk melanjutkan.'));
 if(opening)return opening;
 bound=form;form.inert=true;document.body.dataset.akunId=actor;document.documentElement.dataset.versi=version;
 opening=new Promise<void>((resolve,reject)=>{
  let timer:ReturnType<typeof setTimeout>|undefined;const started=Date.now();
  const fail=()=>{if(timer)clearTimeout(timer);reject(new Error('Penyimpanan perangkat belum siap. Isian tidak dikirim. Buka tampilan lama.'));};
  const check=()=>{if((form as LegacyForm)._luringSiap){resolve();return;}if(Date.now()-started>12000){fail();return;}timer=setTimeout(check,40);};
  const script=document.createElement('script');script.src='/timbangan/static/luring.js?v='+encodeURIComponent(version);script.dataset.inboundQueue='1';script.onload=check;script.onerror=fail;document.body.append(script);
 });
 return opening;
}
