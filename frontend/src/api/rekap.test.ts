import {afterEach,it,expect,vi} from 'vitest';
import {filters,query,detail,unique,readReport,type Page,type Record} from './rekap';
afterEach(()=>vi.unstubAllGlobals());
it('bounds page size, keeps filters and generates a local return target',()=>{
 const f=filters(new URLSearchParams('halaman=2&batas=100&dari=2026-01-01'),{dari:'2026-01-09',sampai:'2026-02-09'});
 expect(f.size).toBe(100);expect(query(f).get('halaman')).toBe('2');
 expect(filters(new URLSearchParams('batas=999&halaman=-1'),{dari:'a',sampai:'b'})).toMatchObject({size:20,page:1});
 const href=detail({id:12} as Record,f,2);expect(href.startsWith('/timbangan/transaksi/12?kembali=')).toBe(true);expect(decodeURIComponent(href)).toContain('posisi=12');
});
it('deduplicates repeated cards across recovered batches',()=>{
 const first={halaman:1,baris:[{id:1},{id:2}]} as Page,second={halaman:2,baris:[{id:2},{id:3}]} as Page;
 expect(unique([first,second]).map(x=>x.row.id)).toEqual([1,2,3]);
});
it('rejects a successful response for a different session scope',async()=>{
 vi.stubGlobal('fetch',async()=>({ok:true,headers:new Headers({'content-type':'application/json'}),text:async()=>JSON.stringify({contract:1,scope:'other'})}));
 await expect(readReport('',new AbortController().signal,'own')).rejects.toMatchObject({status:409});
});
it('rejects a partial successful summary instead of rendering zero or crashing',async()=>{
 vi.stubGlobal('fetch',async()=>({ok:true,headers:new Headers({'content-type':'application/json'}),text:async()=>JSON.stringify({contract:1,scope:'own',filter:{dari:'2026-01-01',sampai:'2026-01-31'},ringkasan:{jumlah:0}})}));
 await expect(readReport('',new AbortController().signal,'own')).rejects.toMatchObject({status:503});
});
