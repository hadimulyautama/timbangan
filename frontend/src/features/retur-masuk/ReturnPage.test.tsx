import {beforeEach,afterEach,it,expect,vi} from 'vitest';
import {render,screen,fireEvent,waitFor,cleanup} from '@testing-library/react';
import {MemoryRouter,Routes,Route} from 'react-router-dom';
import {ReturnPage} from './ReturnPage';
import {attachLegacyQueue} from '../barang-masuk/legacyQueue';
vi.mock('../barang-masuk/legacyQueue',()=>({attachLegacyQueue:vi.fn().mockResolvedValue(undefined)}));
const context={contract:1,scope:'scope-a',akun:'1',nama:'Operator sintetis',peran:'Petugas Timbang',zona:'Asia/Jakarta',versi:'142',perangkat:'UJI',navigasi:[{href:'/timbangan/',label:'Beranda'}]};
const form={jenis_kode:'RETUR_PELANGGAN',nama:'Retur dari pelanggan',arah:'RETUR_MASUK',ringkasan:'Aturan kanonis',kode_perkiraan:'PERKIRAAN-UJI',kunci:'c1f52ad0-53e8-4d06-9610-939801112233',waktu:'2026-12-13T15:00',tara_isian:'0.2500',muatan_curah:false,kapasitas:'20.000 kg',batas_teks:{nomor_polisi:20,nama_sopir:100},pihak_label:'Pelanggan',pihak_field:'supplier_id',pesanan:[{id:'45',label:'JASA-UJI · Pemilik sintetis · 800 kg · 1 truk'},{id:'46',label:'JASA-LAIN · Pemilik lain · 0 kg'}],pihak:[{id:'7',nama:'Pemilik sintetis',kelompok:'Sering datang'},{id:'8',nama:'Pemilik sintetis',kelompok:'Lainnya'}],kendaraan:[],sopir:[]};
const answer={...context,formulir:form,pilihan:[{kode:'DINAMIS_UJI',nama:'Komoditas dinamis',ringkasan:'Dari master'}]};
const response=(d:unknown,status=200)=>new Response(JSON.stringify(d),{status,headers:{'Content-Type':'application/json'}});
function start(){return render(<MemoryRouter initialEntries={['/timbang/RETUR_PELANGGAN']}><Routes><Route path="/timbang/:kind" element={<ReturnPage/>}/></Routes></MemoryRouter>);}
beforeEach(()=>{localStorage.clear();Object.defineProperty(document,'visibilityState',{configurable:true,value:'visible'});vi.mocked(attachLegacyQueue).mockReset().mockResolvedValue(undefined);vi.stubGlobal('fetch',vi.fn(async(url:string)=>response(url.endsWith('/konteks')?context:answer)));});
afterEach(()=>{cleanup();vi.unstubAllGlobals();});
it('keeps generic Native customer ID, raw weight/key and no tare for return',async()=>{
 start();const save=await screen.findByRole('button',{name:'Simpan timbang pertama'});await waitFor(()=>expect(save).toBeEnabled());const f=save.closest('form')!;
 expect(f.querySelector('[name=berat_kg]')).toHaveFocus();expect(f).toHaveAttribute('action','/timbangan/timbang/RETUR_PELANGGAN');expect(f.querySelector('[name=pelanggan_id]')).toBeNull();expect(f.querySelector('[name=tara_per_karung_kg]')).toBeNull();expect(f.querySelector('[name=jasa_id]')).toBeNull();
 const owner=screen.getByRole('combobox',{name:'Pelanggan'});fireEvent.change(owner,{target:{value:'Pemilik'}});fireEvent.keyDown(owner,{key:'ArrowDown'});fireEvent.keyDown(owner,{key:'Enter'});
 fireEvent.input(f.querySelector('[name=berat_kg]')!,{target:{value:'13.600'}});expect(new FormData(f).get('supplier_id')).toBe('7');expect(new FormData(f).get('berat_kg')).toBe('13.600');expect(new FormData(f).get('kunci')).toBe(form.kunci);
 expect(screen.getByText('Retur tanpa potongan tara. Berat barang adalah selisih berat truk bermuatan dan kosong.')).toBeInTheDocument();expect(screen.getByLabelText('Nomor surat jalan (boleh kosong)')).toBeInTheDocument();expect(document.querySelectorAll('#menu-timbang')).toHaveLength(1);
});
it('does not attach a stale-session form and keeps the existing session recovery',async()=>{
 vi.mocked(fetch).mockImplementation(async(url)=>response(String(url).endsWith('/konteks')?{...context,scope:'foreign'}:answer));start();await screen.findByText('Sesi berubah. Muat ulang formulir.');expect(attachLegacyQueue).not.toHaveBeenCalled();
});
it('rejects a wrong-direction API response and offers Native fallback',async()=>{
 vi.mocked(fetch).mockImplementation(async(url)=>response(String(url).endsWith('/konteks')?context:{...answer,formulir:{...form,arah:'MASUK'}}));start();await screen.findByText('Formulir Retur Masuk tidak sesuai.');expect(screen.getByRole('link',{name:'Buka tampilan lama'})).toBeVisible();expect(attachLegacyQueue).not.toHaveBeenCalled();
});
it('selection keeps Native guidance and authorized destination',async()=>{
 render(<MemoryRouter initialEntries={['/pilih/RETUR_MASUK']}><Routes><Route path="/pilih/RETUR_MASUK" element={<ReturnPage selection/>}/></Routes></MemoryRouter>);
 expect(await screen.findByText('Barang apa yang kembali ditulis di catatan. Retur tidak dipotong tara; beratnya langsung dari selisih truk bermuatan dan kosong. Pembandingnya surat jalan retur.')).toBeVisible();expect(screen.getByRole('link',{name:/Komoditas dinamis/})).toHaveAttribute('href','/timbangan/timbang/DINAMIS_UJI');
});
