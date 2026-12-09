import {afterEach,it,expect,vi} from 'vitest';
import {readDetail} from './detail';
afterEach(()=>vi.unstubAllGlobals());
it('reports a disconnected transport without an empty ticket',async()=>{
 vi.stubGlobal('fetch',vi.fn().mockRejectedValue(new TypeError('fetch failed')));
 await expect(readDetail('1','',new AbortController().signal,'scope-a')).rejects.toThrow('Tidak terhubung');
});
it('rejects malformed JSON and a mismatched session scope',async()=>{
 vi.stubGlobal('fetch',vi.fn().mockResolvedValue(new Response('{broken',{headers:{'Content-Type':'application/json'}})));
 await expect(readDetail('1','',new AbortController().signal,'scope-a')).rejects.toThrow('Respons rincian belum tersedia');
 vi.stubGlobal('fetch',vi.fn().mockResolvedValue(new Response(JSON.stringify({contract:3,scope:'scope-b'}),{headers:{'Content-Type':'application/json'}})));
 await expect(readDetail('1','',new AbortController().signal,'scope-a')).rejects.toThrow('Sesi berubah');
});
it('keeps cancellation as cancellation so a late response cannot replace navigation',async()=>{
 vi.stubGlobal('fetch',vi.fn().mockRejectedValue(new DOMException('Aborted','AbortError')));
 await expect(readDetail('1','',new AbortController().signal,'scope-a')).rejects.toMatchObject({name:'AbortError'});
});

it('does not consume a legacy data contract as completed inspection detail',async()=>{
 vi.stubGlobal('fetch',vi.fn().mockResolvedValue(new Response(JSON.stringify({contract:1,scope:'scope-a'}),{headers:{'Content-Type':'application/json'}})));
 await expect(readDetail('1','',new AbortController().signal,'scope-a')).rejects.toThrow('Versi rincian berbeda');
});

it('asks Shipping only after the compatible detail reader selects Native',async()=>{
 const native={contract:3,scope:'scope-a',state:'native',ticket:null,native_href:'/timbangan/transaksi/7?mode=native',back_href:'/timbangan/transaksi',actions:[]};
 const shipping={...native,contract:1,state:'detail',ticket:{id:7,pengiriman:{}}};
 const fetch=vi.fn().mockResolvedValueOnce(new Response(JSON.stringify(native),{headers:{'Content-Type':'application/json'}})).mockResolvedValueOnce(new Response(JSON.stringify(shipping),{headers:{'Content-Type':'application/json'}}));
 vi.stubGlobal('fetch',fetch);
 expect(await readDetail('7','',new AbortController().signal,'scope-a')).toEqual(shipping);
 expect(fetch.mock.calls[1][0]).toContain('/timbangan/api/v1/detail-pengiriman?');
});
it('keeps whole Native fallback when an older backend has no Shipping endpoint',async()=>{
 const native={contract:3,scope:'scope-a',state:'native',ticket:null,native_href:'/timbangan/transaksi/7?mode=native',back_href:'/timbangan/transaksi',actions:[]};
 vi.stubGlobal('fetch',vi.fn().mockResolvedValueOnce(new Response(JSON.stringify(native),{headers:{'Content-Type':'application/json'}})).mockResolvedValueOnce(new Response(JSON.stringify({detail:'Not Found'}),{status:404,headers:{'Content-Type':'application/json'}})));
 expect(await readDetail('7','',new AbortController().signal,'scope-a')).toEqual(native);
});
it('does not turn an access denial at the new endpoint into Native fallback',async()=>{
 const native={contract:3,scope:'scope-a',state:'native',ticket:null};
 vi.stubGlobal('fetch',vi.fn().mockResolvedValueOnce(new Response(JSON.stringify(native),{headers:{'Content-Type':'application/json'}})).mockResolvedValueOnce(new Response(JSON.stringify({code:'FORBIDDEN',message:'Akses ditolak'}),{status:403,headers:{'Content-Type':'application/json'}})));
 await expect(readDetail('7','',new AbortController().signal,'scope-a')).rejects.toMatchObject({status:403});
});
