import {beforeEach,afterEach,it,expect,vi} from 'vitest';
import {render,screen,fireEvent,waitFor,cleanup} from '@testing-library/react';
import {MemoryRouter,Routes,Route} from 'react-router-dom';
import {JasaPage} from './JasaPage';
import {attachLegacyQueue} from '../barang-masuk/legacyQueue';
vi.mock('../barang-masuk/legacyQueue',()=>({attachLegacyQueue:vi.fn().mockResolvedValue(undefined)}));
const context={contract:1,scope:'scope-a',akun:'1',nama:'Operator sintetis',peran:'Petugas Timbang',zona:'Asia/Jakarta',versi:'142',perangkat:'UJI',navigasi:[{href:'/timbangan/',label:'Beranda'}]};
const form={jenis_kode:'GABAH_KERING',nama:'Gabah Kering',arah:'MASUK',ringkasan:'Aturan kanonis',kode_perkiraan:'PERKIRAAN-UJI',kunci:'c1f52ad0-53e8-4d06-9610-939801112233',waktu:'2026-12-13T15:00',tara_isian:'0.2500',muatan_curah:false,kapasitas:'20.000 kg',batas_teks:{nomor_polisi:20,nama_sopir:100},jasa:true,pesanan:[{id:'45',label:'JASA-UJI · Pemilik sintetis · 800 kg · 1 truk'},{id:'46',label:'JASA-LAIN · Pemilik lain · 0 kg'}],pihak:[{id:'7',nama:'Pemilik sintetis',kelompok:'Sering datang'},{id:'8',nama:'Pemilik sintetis',kelompok:'Lainnya'}],kendaraan:[],sopir:[]};
const answer={...context,formulir:form,pilihan:[{kode:'DINAMIS_UJI',nama:'Komoditas dinamis',ringkasan:'Dari master'}]};
const response=(d:unknown,status=200)=>new Response(JSON.stringify(d),{status,headers:{'Content-Type':'application/json'}});
function start(){return render(<MemoryRouter initialEntries={['/jasa/GABAH_KERING']}><Routes><Route path="/jasa/:kind" element={<JasaPage/>}/></Routes></MemoryRouter>);}
beforeEach(()=>{localStorage.clear();Object.defineProperty(document,'visibilityState',{configurable:true,value:'visible'});vi.mocked(attachLegacyQueue).mockReset().mockResolvedValue(undefined);vi.stubGlobal('fetch',vi.fn(async(url:string)=>response(url.endsWith('/konteks')?context:answer)));});
afterEach(()=>{cleanup();vi.unstubAllGlobals();});
it('posts a customer and existing order to the unchanged Jasa endpoint, preserving raw weight and draft key',async()=>{
 start();const save=await screen.findByRole('button',{name:'Simpan timbang pertama'});await waitFor(()=>expect(save).toBeEnabled());const f=save.closest('form')!;
 expect(f).toHaveAttribute('action','/timbangan/jasa/GABAH_KERING');expect(f.querySelector('[name=supplier_id]')).toBeNull();
 const owner=screen.getByRole('combobox',{name:'Pemilik barang'});fireEvent.change(owner,{target:{value:'Pemilik'}});fireEvent.keyDown(owner,{key:'ArrowDown'});fireEvent.keyDown(owner,{key:'Enter'});
 fireEvent.change(screen.getByLabelText('Pesanan'),{target:{value:'45'}});const w=f.querySelector<HTMLInputElement>('[name=berat_kg]')!;fireEvent.input(w,{target:{value:'13.600'}});
 expect(new FormData(f).get('pelanggan_id')).toBe('7');expect(new FormData(f).get('jasa_id')).toBe('45');expect(new FormData(f).get('berat_kg')).toBe('13.600');expect(new FormData(f).get('kunci')).toBe(form.kunci);
 f.querySelector<HTMLInputElement>('[name=pelanggan_id]')!.value='8';fireEvent(f,new Event('draf-dipulihkan',{bubbles:true}));await waitFor(()=>expect(owner).toHaveValue('Pemilik sintetis'));expect(new FormData(f).get('pelanggan_id')).toBe('8');expect(w.value).toBe('13.600');
 expect(document.querySelectorAll('#menu-timbang')).toHaveLength(1);expect(screen.getByRole('heading',{name:'Timbang pertama'})).toBeVisible();
});
it('does not add an order field when Native has no running orders',async()=>{
 vi.mocked(fetch).mockImplementation(async(url)=>response(String(url).endsWith('/konteks')?context:{...answer,formulir:{...form,pesanan:[]}}));start();await screen.findByText('Belum ada pesanan jasa yang berjalan — tiket ini jadi pesanan baru.');expect(document.querySelector('[name=jasa_id]')).toBeNull();
});
it('free-text owners and revoked scope cannot be submitted',async()=>{
 start();const save=await screen.findByRole('button',{name:'Simpan timbang pertama'});await waitFor(()=>expect(save).toBeEnabled());const q=screen.getByRole('combobox',{name:'Pemilik barang'});fireEvent.change(q,{target:{value:'Nama rekaan'}});expect(new FormData(save.closest('form')!).get('pelanggan_id')).toBe('');expect(q).toBeInvalid();
 vi.mocked(fetch).mockResolvedValue(response({...context,scope:'other-company'}));fireEvent(document,new Event('visibilitychange'));await screen.findByText('Sesi berubah. Isian tetap disimpan di perangkat.');expect(save.closest('form')!.closest('[hidden]')).not.toBeNull();
});
it('does not render a stale-company or wrong Jasa form and offers Native fallback',async()=>{
 vi.mocked(fetch).mockImplementation(async(url)=>response(String(url).endsWith('/konteks')?{...context,scope:'other-company'}:answer));start();await screen.findByText('Sesi berubah. Muat ulang formulir.');expect(screen.queryByRole('combobox',{name:'Pemilik barang'})).toBeNull();expect(attachLegacyQueue).not.toHaveBeenCalled();
});
