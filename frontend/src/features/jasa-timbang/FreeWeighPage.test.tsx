import {beforeEach,afterEach,it,expect,vi} from 'vitest';
import {render,screen,fireEvent,waitFor,cleanup} from '@testing-library/react';
import {MemoryRouter,Routes,Route} from 'react-router-dom';
import {FreeWeighPage} from './FreeWeighPage';
import {attachLegacyQueue} from '../barang-masuk/legacyQueue';
vi.mock('../barang-masuk/legacyQueue',()=>({attachLegacyQueue:vi.fn().mockResolvedValue(undefined)}));
const context={contract:1,scope:'scope-a',akun:'1',nama:'Operator sintetis',peran:'Petugas Timbang',zona:'Asia/Jakarta',versi:'synthetic',perangkat:'UJI',navigasi:[{href:'/timbangan/',label:'Beranda'}]};
const form={jenis_kode:'BEBAS',nama:'Timbang Bebas',arah:'BEBAS',ringkasan:'Aturan kanonis',kode_perkiraan:'BBS-PERKIRAAN',kunci:'c1f52ad0-53e8-4d06-9610-939801112233',waktu:'2026-12-14T01:00',tara_isian:'',muatan_curah:false,kapasitas:'20.000 kg',batas_teks:{nomor_polisi:20,nama_sopir:100},pihak_label:'Pemilik barang',pihak_field:'supplier_id',pihak:[{id:'7',nama:'Pemilik sintetis',kelompok:'Sering datang'}],kendaraan:[],sopir:[],bebas:{nopol_wajib:false,cara_awal:'DUA_KALI',cara_pilihan:[{nilai:'DUA_KALI',judul:'Dua kali',bantu:'Bermuatan lalu kosong — netto dihitung sendiri.',jumlah_karung_wajib:false},{nilai:'SEKALI',judul:'Sekali saja',bantu:'Langsung selesai. Tidak ada pembanding.',jumlah_karung_wajib:true}],tinjauan:'Dua kali: tiket tetap terbuka untuk timbang kedua. Sekali saja: langsung diselesaikan oleh server.',panduan_timbang:'Dua kali: bermuatan lalu kosong. Sekali saja: langsung selesai, tanpa pembanding.'}};
const response=(d:unknown,status=200)=>new Response(JSON.stringify(d),{status,headers:{'Content-Type':'application/json'}});
function start(){return render(<MemoryRouter initialEntries={['/timbang/BEBAS']}><Routes><Route path="/timbang/:kind" element={<FreeWeighPage/>}/></Routes></MemoryRouter>);}
beforeEach(()=>{localStorage.clear();vi.mocked(attachLegacyQueue).mockReset().mockResolvedValue(undefined);vi.stubGlobal('fetch',vi.fn(async(url:string)=>response(url.endsWith('/konteks')?context:{...context,formulir:form})));});
afterEach(()=>{cleanup();vi.unstubAllGlobals();});
it('renders server-owned once/twice controls and preserves raw Native fields and key',async()=>{
 start();const save=await screen.findByRole('button',{name:'Simpan timbang pertama'});await waitFor(()=>expect(save).toBeEnabled());const f=save.closest('form')!;
 expect(f).toHaveAttribute('action','/timbangan/timbang/BEBAS');expect(screen.getByLabelText('Nomor polisi')).not.toBeRequired();expect(f.querySelector('[name=pelanggan_id]')).toBeNull();
 const party=screen.getByRole('combobox',{name:'Pemilik barang'});fireEvent.change(party,{target:{value:'Pemilik'}});fireEvent.keyDown(party,{key:'ArrowDown'});fireEvent.keyDown(party,{key:'Enter'});
 fireEvent.input(screen.getByLabelText('Berat truk bermuatan'),{target:{value:'13.600'}});fireEvent.input(screen.getByLabelText('Tara (bila ada) (boleh kosong)'),{target:{value:'0.250'}});
 expect(screen.getByLabelText('Jumlah karung')).not.toBeRequired();fireEvent.click(screen.getByRole('radio',{name:/Sekali saja/}));expect(screen.getByLabelText('Jumlah karung')).toBeRequired();
 expect(new FormData(f).get('cara_timbang')).toBe('SEKALI');expect(new FormData(f).get('berat_kg')).toBe('13.600');expect(new FormData(f).get('tara_lain_kg')).toBe('0.250');expect(new FormData(f).get('supplier_id')).toBe('7');expect(new FormData(f).get('kunci')).toBe(form.kunci);
 expect(f.querySelector('[name=tara_per_karung_kg]')).toBeNull();expect(f.querySelector('[name=berat_acuan_kg]')).toBeNull();expect(screen.queryByText('Sebelum bongkar')).toBeNull();expect(document.querySelectorAll('#menu-timbang')).toHaveLength(1);
});
it('native draft restoration drives UI requirements without replacing request key',async()=>{
 start();const save=await screen.findByRole('button',{name:'Simpan timbang pertama'});await waitFor(()=>expect(save).toBeEnabled());const f=save.closest('form')!;
 (f.elements.namedItem('cara_timbang') as RadioNodeList).value='SEKALI';f.dispatchEvent(new Event('draf-dipulihkan'));
 await waitFor(()=>expect(screen.getByLabelText('Jumlah karung')).toBeRequired());expect(new FormData(f).get('kunci')).toBe(form.kunci);
});
it('rejects another direction before mounting or queue attachment',async()=>{
 vi.mocked(fetch).mockImplementation(async(url)=>response(String(url).endsWith('/konteks')?context:{...context,formulir:{...form,arah:'MASUK'}}));
 start();await screen.findByText('Formulir Jasa Timbang tidak sesuai.');expect(attachLegacyQueue).not.toHaveBeenCalled();expect(screen.getByRole('link',{name:'Buka tampilan lama'})).toBeVisible();
});
