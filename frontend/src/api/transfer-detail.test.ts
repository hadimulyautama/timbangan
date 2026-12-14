import {it,expect,vi,afterEach} from 'vitest';
import {readDetail} from './detail';
const response=(v:unknown,status=200)=>new Response(JSON.stringify(v),{status,headers:{'Content-Type':'application/json'}});
const native={contract:3,scope:'a',state:'native',ticket:null,native_href:'/timbangan/transaksi/7?mode=native',back_href:'/timbangan/transaksi',actions:[]};
function enable(){const m=document.createElement('meta');m.name='teraflow-detail-transfer';m.content='1';document.head.append(m);}
afterEach(()=>{document.querySelector('meta[name="teraflow-detail-transfer"]')?.remove();vi.unstubAllGlobals();});
it('uses Transfer contract before unrelated adapters, preserves server values and actions',async()=>{
 enable();const detail={...native,contract:1,state:'detail',ticket:{id:7,arah:'TRANSFER',timbang1_kg:'13600.000',transfer:{lintasan:'G1 → Silo'}},actions:[{label:'Lanjutkan timbang kedua',href:'/timbangan/tiket/7'}]};
 vi.stubGlobal('fetch',vi.fn(async(url:string)=>response(url.includes('/v3/')?native:detail)));
 const d=await readDetail('7','/timbangan/transaksi?hal=4',new AbortController().signal,'a');expect(d.contract).toBe(3);expect(d.ticket?.timbang1_kg).toBe('13600.000');expect(d.actions).toEqual(detail.actions);expect(fetch).toHaveBeenCalledTimes(2);
});
it('does not substitute Native success for revoked/stale scope or unavailable read',async()=>{
 enable();vi.stubGlobal('fetch',vi.fn().mockResolvedValueOnce(response(native)).mockResolvedValueOnce(response({...native,contract:1,scope:'foreign'})));
 await expect(readDetail('7','',new AbortController().signal,'a')).rejects.toMatchObject({status:409});
 vi.mocked(fetch).mockReset().mockResolvedValueOnce(response(native)).mockResolvedValueOnce(response({code:'ACCESS_DENIED'},403));
 await expect(readDetail('7','',new AbortController().signal,'a')).rejects.toMatchObject({status:403});
});
it('an absent narrow endpoint on rollback continues to the complete Native route',async()=>{
 enable();vi.stubGlobal('fetch',vi.fn().mockResolvedValueOnce(response(native)).mockResolvedValueOnce(response({detail:'Not Found'},404)).mockResolvedValueOnce(response({detail:'Not Found'},404)));
 expect((await readDetail('7','',new AbortController().signal,'a')).state).toBe('native');
});
