import {afterEach,expect,it,vi} from 'vitest';
import {historyAddress,historyCsv,historyParams,historyQuery,historyTarget,readHistory,validateHistoryAppend} from '../../api/riwayat';
import {historyBody,historyRow} from './fixtures';
const response=(v:unknown,status=200)=>new Response(JSON.stringify(v),{status,headers:{'content-type':'application/json'}});
afterEach(()=>{vi.unstubAllGlobals();vi.useRealTimers();});
it('keeps Native query names, defaults, allowed limits and literal search text',()=>{
 const q=historyQuery(new URLSearchParams('hal=-1&per_halaman=999&cari=_%25+A%26B&arah=RETUR&posisi=51'));
 expect(q).toMatchObject({hal:1,per_halaman:20,cari:'_% A&B',arah:'RETUR',posisi:51});
 expect(historyParams(q).get('cari')).toBe('_% A&B');
 for(const n of [10,20,50,100])expect(historyQuery(new URLSearchParams('per_halaman='+n)).per_halaman).toBe(n);
});
it('retains all filters and local return context, while CSV carries dates only',()=>{
 const q=historyQuery(new URLSearchParams('hal=3&per_halaman=50&dari=2026-12-01&sampai=2026-12-13&arah=RETUR&jenis=PK&status=KURANG&tiket=SELESAI&cari=A%26B'));
 const back=historyAddress(q,3,51),target=historyTarget('/transaksi/51/cetak',q,3);
 expect(new URLSearchParams(back.split('?')[1]).get('posisi')).toBe('51');
 expect(new URLSearchParams(target.split('?')[1]).get('kembali')).toBe(historyAddress(q,3));
 expect([...new URLSearchParams(historyCsv(q).split('?')[1]).keys()]).toEqual(['dari','sampai']);
 expect(historyParams(q).get('cari')).toBe('A&B');
});
it('reads exactly one bounded GET with scope and no credentials in the URL',async()=>{
 vi.stubGlobal('fetch',vi.fn().mockResolvedValue(response(historyBody)));
 const q=historyQuery(new URLSearchParams());expect(await readHistory(q,new AbortController().signal,historyBody.scope)).toEqual(historyBody);
 expect(fetch).toHaveBeenCalledTimes(1);expect(fetch).toHaveBeenCalledWith('/timbangan/api/v1/riwayat?hal=1&per_halaman=20',expect.objectContaining({credentials:'same-origin',cache:'no-store',redirect:'error',headers:{Accept:'application/json','X-TeraFlow-Scope':historyBody.scope}}));
});
it.each([401,403,409])('preserves session HTTP%s instead of returning an empty result',async status=>{
 vi.stubGlobal('fetch',vi.fn().mockResolvedValue(response({},status)));await expect(readHistory(historyQuery(new URLSearchParams()),new AbortController().signal)).rejects.toMatchObject({status});
});
it.each([
 {...historyBody,password_hash:'must-never-display'},
 {...historyBody,rows:[{...historyRow,raw_model:{secret:'must-never-display'}}]},
 {...historyBody,rows:[historyRow,historyRow]},
 {...historyBody,pagination:{...historyBody.pagination,per_halaman:100}},
 {...historyBody,navigasi:[{href:'https://outside.invalid/',label:'outside'}]},
 {...historyBody,rows:[{...historyRow,can_print:'true'}]},
])('rejects extra/private fields, duplicates and malformed contracts',async body=>{
 vi.stubGlobal('fetch',vi.fn().mockResolvedValue(response(body)));await expect(readHistory(historyQuery(new URLSearchParams()),new AbortController().signal)).rejects.toBeInstanceOf(Error);
});
it('rejects another tenant scope and aborts a late body without accepting it',async()=>{
 vi.stubGlobal('fetch',vi.fn().mockResolvedValue(response(historyBody)));await expect(readHistory(historyQuery(new URLSearchParams()),new AbortController().signal,'foreign-scope')).rejects.toMatchObject({status:409});
 const c=new AbortController();vi.mocked(fetch).mockImplementation(async()=>{c.abort();return response(historyBody);});await expect(readHistory(historyQuery(new URLSearchParams()),c.signal)).rejects.toBeInstanceOf(Error);
});
it('accepts only a consecutive, same-context mobile batch with no duplicate id',()=>{
 const first={...historyBody,pagination:{...historyBody.pagination,total:21,jumlah_halaman:2}},next={...first,pagination:{...first.pagination,hal:2},rows:[{...historyRow,id:52}]};
 expect(()=>validateHistoryAppend(first,first,next,new Set([51]))).not.toThrow();
 for(const changed of [{...next,scope:'other'},{...next,context:'changed'},{...next,versi:'other'},{...next,can_delete:true},{...next,pagination:{...next.pagination,total:22}},{...next,pagination:{...next.pagination,hal:3}},{...next,rows:[historyRow]}])expect(()=>validateHistoryAppend(first,first,changed,new Set([51]))).toThrow();
});
