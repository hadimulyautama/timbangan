import {beforeEach,afterEach,it,expect,vi} from 'vitest';
import {render,screen,fireEvent,waitFor,cleanup} from '@testing-library/react';
import {MemoryRouter,Routes,Route} from 'react-router-dom';
import {TransferPage} from './TransferPage';
import {attachLegacyQueue} from '../barang-masuk/legacyQueue';
vi.mock('../barang-masuk/legacyQueue',()=>({attachLegacyQueue:vi.fn().mockResolvedValue(undefined)}));
const context={contract:1,scope:'scope-a',akun:'1',nama:'Operator sintetis',peran:'Petugas Timbang',zona:'Asia/Jakarta',versi:'synthetic',perangkat:'UJI',navigasi:[{href:'/timbangan/',label:'Beranda'}]};
const form={jenis_kode:'TRANSFER',nama:'Transfer Internal',arah:'TRANSFER',ringkasan:'Aturan kanonis',kode_perkiraan:'TRF-PERKIRAAN',kunci:'c1f52ad0-53e8-4d06-9610-939801112233',waktu:'2026-12-14T12:00',tara_isian:'0.2500',muatan_curah:false,kapasitas:'20.000 kg',batas_teks:{nomor_polisi:20,nama_sopir:100},pihak:[],kendaraan:[],sopir:[],transfer:{nopol_wajib:false,tidak_lengkap:false,asal:[{nilai:'1',nama:'Gudang 1 sintetis'}],tujuan:[{nilai:'silo:4',nama:'Silo sintetis C1'}]}};
const response=(d:unknown)=>new Response(JSON.stringify(d),{headers:{'Content-Type':'application/json'}});
function start(){return render(<MemoryRouter initialEntries={['/timbang/TRANSFER']}><Routes><Route path="/timbang/:kind" element={<TransferPage/>}/></Routes></MemoryRouter>);}
beforeEach(()=>{localStorage.clear();vi.mocked(attachLegacyQueue).mockReset().mockResolvedValue(undefined);vi.stubGlobal('fetch',vi.fn(async(url:string)=>response(url.endsWith('/konteks')?context:{...context,formulir:form})));});
afterEach(()=>{cleanup();vi.unstubAllGlobals();});
it('authorized location fields preserve raw weight, native form key and old draft text',async()=>{
 start();const save=await screen.findByRole('button',{name:'Simpan timbang pertama'});await waitFor(()=>expect(save).toBeEnabled());const f=save.closest('form')!;
 expect(f).toHaveAttribute('action','/timbangan/timbang/TRANSFER');expect(screen.getByLabelText('Nomor polisi')).not.toBeRequired();expect(screen.getByLabelText('Nama sopir')).toBeRequired();
 expect(f.querySelector('[name=supplier_id]')).toBeNull();expect(f.querySelector('[name=berat_acuan_kg]')).toBeNull();expect(f.querySelector('[name=nomor_acuan]')).toBeNull();
 fireEvent.change(screen.getByLabelText('Asal'),{target:{value:'1'}});fireEvent.change(screen.getByLabelText('Tujuan'),{target:{value:'silo:4'}});fireEvent.input(screen.getByLabelText('Berat truk bermuatan'),{target:{value:'13.600'}});
 expect(new FormData(f).get('berat_kg')).toBe('13.600');expect(new FormData(f).get('tara_per_karung_kg')).toBe('0.2500');expect(new FormData(f).get('lintasan_format')).toBe('1');expect(new FormData(f).get('transfer_tujuan')).toBe('silo:4');
 (f.elements.namedItem('kunci') as HTMLInputElement).value='offline-key-preserved';(f.elements.namedItem('pihak_nama') as HTMLInputElement).value='Catatan draf lama';fireEvent(f,new Event('draf-dipulihkan'));
 expect(new FormData(f).get('kunci')).toBe('offline-key-preserved');expect(screen.getByText(/Catatan lintasan dari draf lama/)).toBeVisible();expect(screen.getByText('Sebelum bongkar')).toBeVisible();expect(document.querySelectorAll('#menu-timbang')).toHaveLength(1);
});
it('wrong family is rejected before the Native queue attaches',async()=>{
 vi.mocked(fetch).mockImplementation(async(url)=>response(String(url).endsWith('/konteks')?context:{...context,formulir:{...form,arah:'MASUK'}}));start();await screen.findByText('Formulir Transfer Internal tidak sesuai.');expect(attachLegacyQueue).not.toHaveBeenCalled();
});
