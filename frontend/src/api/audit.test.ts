import {afterEach,expect,it,vi} from 'vitest';
import {decodeAudit,readAudit} from './audit';
import {fixture} from '../features/audit/audit.fixture';
afterEach(()=>{vi.restoreAllMocks();vi.unstubAllGlobals();});
it('keeps exact displayed precision and rejects a different scope',()=>{
 const v=fixture();expect(decodeAudit(v,'synthetic-scope-a')).toEqual(v);expect(()=>decodeAudit(v,'synthetic-scope-b')).toThrow('Sesi berubah');
 expect(v.baris[0].sebelum[1].nilai).toBe('0.0858');
});
it.each(['extra','missing','bad-link','bad-row','raw-snapshot'])('fails closed for %s',kind=>{
 const v=fixture() as unknown as Record<string,unknown>;
 if(kind==='extra')v.secret='not-a-real-secret';
 if(kind==='missing')delete v.orang;
 if(kind==='bad-link')v.berikutnya='https://other.invalid/audit';
 if(kind==='bad-row')(v.baris as Record<string,unknown>[])[0].id=-1;
 if(kind==='raw-snapshot')(v.baris as Record<string,unknown>[])[0].nilai_sebelum='not-forwarded';
 expect(()=>decodeAudit(v)).toThrow('belum lengkap');
});
it('uses same-origin GET, no-store, scope and the exact filter query',async()=>{
 vi.stubGlobal('fetch',vi.fn(async()=>new Response(JSON.stringify(fixture()),{headers:{'content-type':'application/json'}})));
 await readAudit('?cari=A%26B',new AbortController().signal,'synthetic-scope-a');
 expect(fetch).toHaveBeenCalledWith('/timbangan/api/v1/audit?cari=A%26B',expect.objectContaining({credentials:'same-origin',cache:'no-store',redirect:'error',headers:{Accept:'application/json','X-TeraFlow-Scope':'synthetic-scope-a'}}));
});
it.each([401,403,409,503])('does not accept an error response %s as audit data',async status=>{
 vi.stubGlobal('fetch',vi.fn(async()=>new Response('{}',{status,headers:{'content-type':'application/json'}})));
 await expect(readAudit('',new AbortController().signal)).rejects.toThrow();
});
it('does not accept a login HTML response as audit data',async()=>{
 vi.stubGlobal('fetch',vi.fn(async()=>new Response('<html>Login</html>',{headers:{'content-type':'text/html'}})));
 await expect(readAudit('',new AbortController().signal)).rejects.toThrow('Respons jejak audit');
});
