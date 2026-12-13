import {beforeEach,afterEach,it,expect,vi} from 'vitest';
import {render,screen,fireEvent,waitFor,cleanup} from '@testing-library/react';
import {MemoryRouter} from 'react-router-dom';
import {ShippingPage} from './ShippingPage';
import {attachLegacyQueue} from '../barang-masuk/legacyQueue';
vi.mock('../barang-masuk/legacyQueue',()=>({attachLegacyQueue:vi.fn().mockResolvedValue(undefined)}));
const context={contract:1,scope:'shipping-a',akun:'1',nama:'Operator sintetis',peran:'Petugas Timbang',zona:'Asia/Jakarta',versi:'143',perangkat:'UJI',navigasi:[{href:'/timbangan/',label:'Beranda'}]};
const form={jenis_kode:'PENGIRIMAN',nama:'Pengiriman',arah:'KELUAR',ringkasan:'Aturan dari server',kode_perkiraan:'KLR-PREVIEW',kunci:'c1f52ad0-53e8-4d06-9610-939801112233',waktu:'2026-12-13T15:00',kapasitas:'20.000 kg',batas_teks:{nomor_polisi:20,nama_sopir:100},kendaraan:[{nomor_polisi:'AD 1234 XY',sopir_terakhir:'Synthetic Driver'}],sopir:[{nama:'Synthetic Driver',alias:[]}]};
const response=(d:unknown,status=200)=>new Response(JSON.stringify(d),{status,headers:{'Content-Type':'application/json'}});
function start(){return render(<MemoryRouter><ShippingPage/></MemoryRouter>);}
beforeEach(()=>{localStorage.clear();Object.defineProperty(document,'visibilityState',{configurable:true,value:'visible'});vi.mocked(attachLegacyQueue).mockReset().mockResolvedValue(undefined);vi.stubGlobal('fetch',vi.fn(async(url:string)=>response(url.endsWith('/konteks')?context:{...context,formulir:form})));});
afterEach(()=>{cleanup();vi.unstubAllGlobals();});
it('posts exactly six Native shipping fields with empty-truck weight and stable raw draft',async()=>{
 vi.mocked(attachLegacyQueue).mockImplementation(async(f,a,v)=>{expect(f.querySelector('[name=kunci]')).toHaveValue(form.kunci);expect(a).toBe('1');expect(v).toBe('143');});
 start();const save=await screen.findByRole('button',{name:'Simpan timbang pertama'});await waitFor(()=>expect(save).toBeEnabled());const f=save.closest('form')!;
 expect(f).toHaveAttribute('action','/timbangan/timbang/PENGIRIMAN');expect(f).toHaveAttribute('method','post');expect(f).toHaveAttribute('data-simpan-luring','');
 expect([...new FormData(f).keys()]).toEqual(['kunci','berat_kg','waktu','nomor_polisi','nama_sopir','catatan']);
 const w=screen.getByLabelText('Berat truk kosong');fireEvent.input(w,{target:{value:'13.600'}});expect(new FormData(f).get('berat_kg')).toBe('13.600');fireEvent.input(w,{target:{value:'0.250'}});fireEvent(f,new Event('draf-dipulihkan',{bubbles:true}));expect(w).toHaveValue('0.250');expect(new FormData(f).get('kunci')).toBe(form.kunci);
 expect(screen.queryByRole('combobox',{name:'Supplier'})).toBeNull();expect(screen.queryByRole('link',{name:'Ganti'})).toBeNull();expect(document.querySelectorAll('#menu-timbang')).toHaveLength(1);expect(screen.getByText('Sebelum muat')).toBeVisible();expect(screen.getByText('Setelah muat')).toBeVisible();
});
it('asks shipping backend for advice without parsing weight or accepting a late result',async()=>{
 let release:((r:Response)=>void)|undefined;let n=0;
 vi.mocked(fetch).mockImplementation(async(url)=>{if(String(url).endsWith('/periksa-isian')){if(++n===1)return new Promise<Response>(r=>release=r);return response({contract:1,scope:'shipping-a',errors:{},warnings:{berat_kg:'Pesan server terbaru'},normalized:{}});}return response(String(url).endsWith('/konteks')?context:{...context,formulir:form});});
 start();const save=await screen.findByRole('button',{name:'Simpan timbang pertama'});await waitFor(()=>expect(save).toBeEnabled());const w=screen.getByLabelText('Berat truk kosong');fireEvent.input(w,{target:{value:'13.600'}});await waitFor(()=>expect(release).toBeTypeOf('function'));fireEvent.input(w,{target:{value:'0.250'}});release!(response({contract:1,scope:'shipping-a',errors:{},warnings:{berat_kg:'Pesan lama'},normalized:{}}));await screen.findByText('Pesan server terbaru');expect(screen.queryByText('Pesan lama')).toBeNull();expect(w).toHaveValue('0.250');const sent=vi.mocked(fetch).mock.calls.filter(([u])=>String(u).endsWith('/periksa-isian'));expect(sent.at(-1)![0]).toBe('/timbangan/api/v1/pengiriman-ui/periksa-isian');expect(JSON.parse(String(sent.at(-1)![1]!.body))).toEqual({berat_kg:'0.250',nomor_polisi:''});
});
it('hides previous-company options before queue initialization',async()=>{
 vi.mocked(fetch).mockImplementation(async(url)=>response(String(url).endsWith('/konteks')?{...context,scope:'another-company'}:{...context,formulir:form}));start();await screen.findByText('Sesi berubah. Muat ulang formulir.');expect(screen.queryByLabelText('Berat truk kosong')).toBeNull();expect(attachLegacyQueue).not.toHaveBeenCalled();
});
it('blocks Save until queue is ready and retains explicit Native recovery',async()=>{
 vi.mocked(attachLegacyQueue).mockRejectedValue(new Error('Antrean sintetis tidak tersedia'));start();await screen.findByText('Antrean sintetis tidak tersedia');expect(screen.getByRole('button',{name:'Simpan timbang pertama'})).toBeDisabled();expect(screen.getByRole('link',{name:'Buka tampilan lama'})).toHaveAttribute('href',expect.stringContaining('mode=native'));
});
