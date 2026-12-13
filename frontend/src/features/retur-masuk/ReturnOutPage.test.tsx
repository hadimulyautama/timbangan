import {beforeEach,afterEach,it,expect,vi} from 'vitest';
import {render,screen,fireEvent,waitFor,cleanup} from '@testing-library/react';
import {MemoryRouter,Routes,Route} from 'react-router-dom';
import {ReturnPage} from './ReturnPage';
import {attachLegacyQueue} from '../barang-masuk/legacyQueue';
vi.mock('../barang-masuk/legacyQueue',()=>({attachLegacyQueue:vi.fn().mockResolvedValue(undefined)}));
const context={contract:1,scope:'scope-a',akun:'1',nama:'Operator sintetis',peran:'Petugas Timbang',zona:'Asia/Jakarta',versi:'142',perangkat:'UJI',navigasi:[{href:'/timbangan/',label:'Beranda'}]};
const form={jenis_kode:'RETUR_SUPPLIER',nama:'Retur ke Supplier',arah:'RETUR_KELUAR',ringkasan:'Aturan kanonis',kode_perkiraan:'RTS-PERKIRAAN',kunci:'c1f52ad0-53e8-4d06-9610-939801112233',waktu:'2026-12-13T15:00',tara_isian:'',muatan_curah:false,kapasitas:'20.000 kg',batas_teks:{nomor_polisi:20,nama_sopir:100},pihak_label:'Supplier',pihak_field:'supplier_id',pihak:[{id:'7',nama:'Pemasok sintetis',kelompok:'Sering datang'},{id:'8',nama:'Pemasok sintetis',kelompok:'Lainnya'}],kendaraan:[],sopir:[]};
const answer={...context,formulir:form};
const response=(d:unknown,status=200)=>new Response(JSON.stringify(d),{status,headers:{'Content-Type':'application/json'}});
function start(){return render(<MemoryRouter initialEntries={['/timbang/RETUR_SUPPLIER']}><Routes><Route path="/timbang/:kind" element={<ReturnPage direction="RETUR_KELUAR"/>}/></Routes></MemoryRouter>);}
beforeEach(()=>{localStorage.clear();vi.mocked(attachLegacyQueue).mockReset().mockResolvedValue(undefined);vi.stubGlobal('fetch',vi.fn(async(url:string)=>response(url.endsWith('/konteks')?context:answer)));});
afterEach(()=>{cleanup();vi.unstubAllGlobals();});
it('outgoing return keeps supplier, empty-truck first weight, Native POST and raw retry key',async()=>{
 start();const save=await screen.findByRole('button',{name:'Simpan timbang pertama'});await waitFor(()=>expect(save).toBeEnabled());const f=save.closest('form')!;
 expect(fetch).toHaveBeenCalledWith('/timbangan/api/v1/retur-keluar/formulir/RETUR_SUPPLIER',expect.anything());
 expect(f).toHaveAttribute('action','/timbangan/timbang/RETUR_SUPPLIER');expect(f.querySelector('[name=pelanggan_id]')).toBeNull();expect(f.querySelector('[name=tara_per_karung_kg]')).toBeNull();
 const supplier=screen.getByRole('combobox',{name:'Supplier'});fireEvent.change(supplier,{target:{value:'Pemasok'}});fireEvent.keyDown(supplier,{key:'ArrowDown'});fireEvent.keyDown(supplier,{key:'Enter'});
 fireEvent.input(screen.getByLabelText('Berat truk kosong'),{target:{value:'1.900'}});
 expect(new FormData(f).get('supplier_id')).toBe('7');expect(new FormData(f).get('berat_kg')).toBe('1.900');expect(new FormData(f).get('kunci')).toBe(form.kunci);
 expect(screen.getByText('Sebelum muat')).toBeVisible();expect(screen.getByText('Setelah muat')).toBeVisible();expect(screen.getByText('Tiket akan menunggu timbang kedua setelah muat.')).toBeVisible();
 expect(screen.getByLabelText('Nomor surat jalan (boleh kosong)')).toBeInTheDocument();expect(document.querySelectorAll('#menu-timbang')).toHaveLength(1);
});
it('opposite-direction response cannot mount or enqueue an outgoing form',async()=>{
 vi.mocked(fetch).mockImplementation(async(url)=>response(String(url).endsWith('/konteks')?context:{...answer,formulir:{...form,arah:'RETUR_MASUK',pihak_label:'Pelanggan'}}));
 start();await screen.findByText('Formulir Retur Keluar tidak sesuai.');expect(screen.getByRole('link',{name:'Buka tampilan lama'})).toBeVisible();expect(attachLegacyQueue).not.toHaveBeenCalled();
});
