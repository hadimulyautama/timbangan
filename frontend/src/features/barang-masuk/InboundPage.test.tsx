import {beforeEach,afterEach,it,expect,vi} from 'vitest';
import {render,screen,fireEvent,waitFor,cleanup} from '@testing-library/react';
import {MemoryRouter,Routes,Route} from 'react-router-dom';
import {InboundPage} from './InboundPage';
import {attachLegacyQueue} from './legacyQueue';
vi.mock('./legacyQueue',()=>({attachLegacyQueue:vi.fn().mockResolvedValue(undefined)}));
const context={contract:1,scope:'scope-a',akun:'1',nama:'Operator sintetis',peran:'Petugas Timbang',zona:'Asia/Jakarta',versi:'142',perangkat:'UJI',navigasi:[{href:'/timbangan/',label:'Beranda'}]};
const form={jenis_kode:'GABAH_KERING',nama:'Gabah Kering',arah:'MASUK',ringkasan:'Aturan kanonis',kode_perkiraan:'PERKIRAAN-UJI',kunci:'c1f52ad0-53e8-4d06-9610-939801112233',waktu:'2026-12-13T15:00',tara_isian:'0.2500',muatan_curah:false,kapasitas:'20.000 kg',batas_teks:{nomor_polisi:20,nama_sopir:100},pihak:[{id:'7',nama:'Pemasok sintetis',kelompok:'Sering datang'}],kendaraan:[],sopir:[]};
const answer={...context,formulir:form,pilihan:[{kode:'DINAMIS_UJI',nama:'Komoditas dinamis',ringkasan:'Dari master'}]};
const response=(d:unknown,status=200)=>new Response(JSON.stringify(d),{status,headers:{'Content-Type':'application/json'}});
function start(selection=false){return render(<MemoryRouter initialEntries={[selection?'/pilih/MASUK':'/timbang/GABAH_KERING']}><Routes><Route path="/pilih/MASUK" element={<InboundPage selection/>}/><Route path="/timbang/:kind" element={<InboundPage/>}/></Routes></MemoryRouter>);}
beforeEach(()=>{localStorage.clear();Object.defineProperty(document,'visibilityState',{configurable:true,value:'visible'});vi.mocked(attachLegacyQueue).mockReset().mockResolvedValue(undefined);vi.stubGlobal('fetch',vi.fn(async(url:string)=>response(url.endsWith('/konteks')?context:answer)));});
afterEach(()=>{cleanup();vi.unstubAllGlobals();});
it('opens dynamic server commodities through full navigation, with no write',async()=>{
 start(true);expect(await screen.findByRole('link',{name:/Komoditas dinamis/})).toHaveAttribute('href','/timbangan/timbang/DINAMIS_UJI');expect(document.querySelectorAll('#menu-timbang')).toHaveLength(1);expect(attachLegacyQueue).not.toHaveBeenCalled();expect(vi.mocked(fetch).mock.calls.every(([,o])=>!o?.method||o.method==='GET')).toBe(true);
});
it('mounts the exact Native form before queue initialization and keeps raw payload/draft restoration',async()=>{
 vi.mocked(attachLegacyQueue).mockImplementation(async(f,a,v)=>{expect(f.querySelector('[name=kunci]')).toHaveValue(form.kunci);expect(f.action).toContain('/timbangan/timbang/GABAH_KERING');expect(a).toBe('1');expect(v).toBe('142');});
 start();const save=await screen.findByRole('button',{name:'Simpan timbang pertama'});await waitFor(()=>expect(save).toBeEnabled());
 const f=save.closest('form')!;expect(f).toHaveAttribute('data-simpan-luring','');expect(f).toHaveAttribute('method','post');
 const weight=f.querySelector<HTMLInputElement>('[name=berat_kg]')!;fireEvent.input(weight,{target:{value:'13.600'}});expect(new FormData(f).get('berat_kg')).toBe('13.600');
 const supplier=screen.getByRole('combobox',{name:'Supplier'});fireEvent.change(supplier,{target:{value:'Pemasok'}});fireEvent.click(await screen.findByRole('option',{name:/Pemasok sintetis/}));expect(new FormData(f).get('supplier_id')).toBe('7');
 weight.value='0,250';f.querySelector<HTMLInputElement>('[name=supplier_id]')!.value='7';fireEvent(f,new Event('draf-dipulihkan',{bubbles:true}));await waitFor(()=>expect(supplier).toHaveValue('Pemasok sintetis'));expect(weight.value).toBe('0,250');
 expect([...new FormData(f).keys()]).toEqual(['kunci','berat_kg','waktu','supplier_id','nomor_polisi','nama_sopir','nomor_acuan','berat_acuan_kg','jumlah_karung','tara_per_karung_kg','catatan']);
});
it('does not submit free text as supplier ID and refuses a stale session response',async()=>{
 start();const save=await screen.findByRole('button',{name:'Simpan timbang pertama'});await waitFor(()=>expect(save).toBeEnabled());const q=screen.getByRole('combobox',{name:'Supplier'});fireEvent.change(q,{target:{value:'Tidak dipilih'}});expect(new FormData(save.closest('form')!).get('supplier_id')).toBe('');expect(q).toBeInvalid();
 vi.mocked(fetch).mockResolvedValue(response({...context,scope:'scope-b'}));fireEvent(document,new Event('visibilitychange'));await screen.findByText('Sesi berubah. Isian tetap disimpan di perangkat.');expect(save.closest('form')!.closest('[hidden]')).not.toBeNull();
});
it('blocks before Native queue readiness and keeps the old-page recovery link',async()=>{
 vi.mocked(attachLegacyQueue).mockRejectedValue(new Error('Penyimpanan sintetis gagal'));start();await screen.findByText('Penyimpanan sintetis gagal');expect(screen.getByRole('button',{name:'Simpan timbang pertama'})).toBeDisabled();expect(screen.getByRole('link',{name:'Buka tampilan lama'})).toHaveAttribute('href',expect.stringContaining('mode=native'));
});
it('rejects a model from the previous actor before displaying its options',async()=>{
 vi.mocked(fetch).mockImplementation(async(url)=>response(String(url).endsWith('/konteks')?{...context,scope:'other-company'}:answer));start();await screen.findByText('Sesi berubah. Muat ulang formulir.');expect(screen.queryByRole('combobox',{name:'Supplier'})).toBeNull();expect(attachLegacyQueue).not.toHaveBeenCalled();
});

it('displays backend advice without parsing or replacing typed weights and ignores an old response',async()=>{
 let release:((r:Response)=>void)|undefined;let advice=0;
 vi.mocked(fetch).mockImplementation(async(url,init)=>{
  if(String(url).endsWith('/periksa-isian')){advice++;if(advice===1)return new Promise<Response>(r=>{release=r;});return response({contract:1,scope:'scope-a',errors:{},warnings:{berat_kg:'Pesan backend terbaru'},normalized:{}});}
  return response(String(url).endsWith('/konteks')?context:answer);
 });
 start();const save=await screen.findByRole('button',{name:'Simpan timbang pertama'});await waitFor(()=>expect(save).toBeEnabled());const weight=save.closest('form')!.querySelector<HTMLInputElement>('[name=berat_kg]')!;
 fireEvent.input(weight,{target:{value:'13.600,125'}});await waitFor(()=>expect(release).toBeTypeOf('function'));
 fireEvent.input(weight,{target:{value:'0,250'}});release!(response({contract:1,scope:'scope-a',errors:{},warnings:{berat_kg:'Pesan backend lama'},normalized:{}}));
 await screen.findByText('Pesan backend terbaru');expect(screen.queryByText('Pesan backend lama')).toBeNull();expect(weight.value).toBe('0,250');
 const sent=vi.mocked(fetch).mock.calls.filter(([u])=>String(u).endsWith('/periksa-isian'));expect(JSON.parse(String(sent.at(-1)![1]!.body)).berat_kg).toBe('0,250');
});
