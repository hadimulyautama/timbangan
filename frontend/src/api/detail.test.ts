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
