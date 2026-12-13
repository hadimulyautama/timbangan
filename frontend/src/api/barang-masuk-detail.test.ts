import {it,expect,vi,afterEach} from 'vitest';
import {readDetail} from './detail';
const response=(v:unknown,status=200)=>new Response(JSON.stringify(v),{status,headers:{'Content-Type':'application/json'}});
afterEach(()=>{document.querySelector('meta[name="teraflow-inbound-ui"]')?.remove();vi.unstubAllGlobals();});
it('bridges unsupported v3 to the narrow regular inbound reader and keeps source status exact',async()=>{
 const meta=document.createElement('meta');meta.name='teraflow-inbound-ui';meta.content='1';document.head.append(meta);
 const native={contract:3,scope:'a',state:'native',ticket:null,native_href:'/timbangan/transaksi/5?mode=native',back_href:'/timbangan/transaksi',actions:[]};
 const incoming={contract:1,scope:'a',state:'detail',ticket:{id:5,arah:'MASUK',status_tiket:'TERBUKA',timbang1_kg:'13600.125'},incoming:{status:'tidak_pasti',label:'Status penerimaan belum dapat dipastikan',pesan:'Belum dapat dibaca.'},native_href:native.native_href,back_href:native.back_href,actions:[]};
 vi.stubGlobal('fetch',vi.fn(async(url:string)=>response(url.includes('/v3/')?native:incoming)));
 const d=await readDetail('5','/timbangan/transaksi',new AbortController().signal,'a');
 expect(d.contract).toBe(3);expect(d.ticket?.timbang1_kg).toBe('13600.125');expect('incoming' in d&&d.incoming).toEqual(incoming.incoming);
 expect(vi.mocked(fetch).mock.calls.map(([u])=>String(u))).toEqual([expect.stringContaining('/api/v3/detail?'),expect.stringContaining('/api/v1/barang-masuk/detail/5?')]);
});
it('retains the complete Native detail when receipt/QC enrichment is outside this first-weigh scope',async()=>{
 const meta=document.createElement('meta');meta.name='teraflow-inbound-ui';meta.content='1';document.head.append(meta);
 const native={contract:3,scope:'a',state:'native',ticket:null,native_href:'/timbangan/transaksi/5?mode=native',back_href:'/timbangan/transaksi',actions:[]};
 vi.stubGlobal('fetch',vi.fn(async(url:string)=>response(url.includes('/v3/')?native:{...native,contract:1,native_href:native.native_href+'&ok=Disimpan'})));
 const d=await readDetail('5','/timbangan/transaksi',new AbortController().signal,'a');expect(d.state).toBe('native');expect(d.native_href).toContain('ok=Disimpan');expect(fetch).toHaveBeenCalledTimes(2);
});
