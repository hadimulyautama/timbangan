import {afterEach,beforeEach,it,expect,vi} from 'vitest';
import {readDetail} from './detail';
const options=()=>new AbortController().signal;
const response=(data:unknown)=>new Response(JSON.stringify(data),{headers:{'Content-Type':'application/json'}});
beforeEach(()=>{const m=document.createElement('meta');m.name='teraflow-linked-shipping';m.content='5';document.head.append(m);});
afterEach(()=>{document.querySelectorAll('meta[name="teraflow-linked-shipping"]').forEach(m=>m.remove());vi.unstubAllGlobals();});
it('uses the dedicated GET with session scope and no-store, preserving whole Native fallback',async()=>{
 const fetcher=vi.fn(async()=>response({contract:1,scope:'scope-a',state:'native',ticket:null,native_href:'/timbangan/transaksi/5?mode=native',actions:[]}));vi.stubGlobal('fetch',fetcher);
 const data=await readDetail('5','/timbangan/transaksi',options(),'scope-a');expect(data.state).toBe('native');expect(fetcher).toHaveBeenCalledOnce();
 const [url,init]=fetcher.mock.calls[0] as unknown as [string,RequestInit];expect(url).toContain('/detail-pengiriman-siklus?');expect(init.cache).toBe('no-store');expect(init.headers).toMatchObject({'X-TeraFlow-Scope':'scope-a'});
});
it.each([null,{contract:1,scope:'scope-a',state:'detail',ticket:{id:5}},{contract:1,scope:'scope-a',state:'detail',ticket:{id:6,shipping_cycle:{ticket_id:6,ack:'confirmed'}}}])('rejects malformed or different ticket payload without rendering another cycle',async data=>{
 vi.stubGlobal('fetch',vi.fn(async()=>response(data)));await expect(readDetail('5','',options(),'scope-a')).rejects.toMatchObject({status:503});
});
it('rejects a changed tenant or session before returning ticket data',async()=>{
 vi.stubGlobal('fetch',vi.fn(async()=>response({contract:1,state:'native',scope:'scope-b'})));await expect(readDetail('5','',options(),'scope-a')).rejects.toMatchObject({status:409});
});
