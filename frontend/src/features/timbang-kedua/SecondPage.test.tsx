import {beforeEach,afterEach,it,expect,vi} from 'vitest';
import {render,screen,fireEvent,waitFor,cleanup} from '@testing-library/react';
import {MemoryRouter,Routes,Route} from 'react-router-dom';
import {SecondPage} from './SecondPage';
import {attachLegacyQueue} from '../barang-masuk/legacyQueue';
vi.mock('../barang-masuk/legacyQueue',()=>({attachLegacyQueue:vi.fn().mockResolvedValue(undefined)}));
const context={contract:1,scope:'scope-a',akun:'1',nama:'Operator sintetis',peran:'Petugas Timbang',zona:'Asia/Jakarta',versi:'57',navigasi:[{href:'/timbangan/',label:'Beranda'},{href:'/timbangan/tiket',label:'Tiket Aktif'}]};
const model={id:7,jasa:false,arah:'MASUK',kode:'UJI-7',nama:'Gabah Basah',pihak:'Pemasok sintetis',nomor_polisi:'UJI 7',nama_sopir:'Sopir sintetis',first_weight:'15.000 kg',first_time:'16/12/2026 08:00',action:'/timbangan/tiket/7',preview:'/timbangan/tiket/7/pratinjau',kunci:'c1f52ad0-53e8-4d06-9610-939801112233',back_href:'/timbangan/tiket?tab=truk&q=UJI&halaman=3',guide:'Aturan server',curah:false,tara_hint:'Nilai tersimpan · sampling historis #4',waktu_label:'16/12/2026 08:05',values:{berat_kg:'',waktu:'2026-12-16T08:05:00.001',jumlah_karung:'200',tara_per_karung_kg:'0.0000',berat_acuan_kg:'9900',nomor_acuan:'NOTA-UJI',catatan:'Catatan tersimpan'},koreksi_href:'/timbangan/transaksi/7/koreksi',batal_action:'/timbangan/transaksi/7/batal',tutup_action:'/timbangan/tiket/7/tutup'};
const response=(d:unknown,status=200)=>new Response(JSON.stringify(d),{status,headers:{'Content-Type':'application/json'}});
function start(){return render(<MemoryRouter initialEntries={['/tiket/7']}><Routes><Route path="/tiket/:id" element={<SecondPage/>}/></Routes></MemoryRouter>);}
beforeEach(()=>{localStorage.clear();Object.defineProperty(document,'visibilityState',{configurable:true,value:'visible'});Object.defineProperty(navigator,'onLine',{configurable:true,value:true});vi.mocked(attachLegacyQueue).mockReset().mockResolvedValue(undefined);vi.stubGlobal('fetch',vi.fn(async(url:string)=>response(url.endsWith('/konteks')?context:{...context,formulir:structuredClone(model),redirect:null})));HTMLDialogElement.prototype.showModal=function(){this.open=true;};HTMLDialogElement.prototype.close=function(){this.open=false;this.dispatchEvent(new Event('close'));};});
afterEach(()=>{cleanup();vi.unstubAllGlobals();});
it('keeps exact Native actions, raw defaults and one canonical shell; queue is sole sender',async()=>{
 vi.mocked(attachLegacyQueue).mockImplementation(async(f,a,v)=>{expect(f).toHaveAttribute('action',model.action);expect(f.querySelector('[name=kunci]')).toHaveValue(model.kunci);expect(a).toBe('1');expect(v).toBe('57');});start();const save=await screen.findByRole('button',{name:'Selesaikan penimbangan'});await waitFor(()=>expect(save).toBeEnabled());const f=save.closest('form')!;
 expect([...new FormData(f).keys()]).toEqual(['kunci','berat_kg','waktu','jumlah_karung','tara_per_karung_kg','nomor_acuan','berat_acuan_kg','catatan']);expect(new FormData(f).get('tara_per_karung_kg')).toBe('0.0000');expect(f).toHaveAttribute('data-fw-stage','second');expect(document.querySelectorAll('#menu-timbang')).toHaveLength(1);expect(document.querySelectorAll('form form')).toHaveLength(0);expect(document.querySelectorAll('form')).toHaveLength(3);
 expect(screen.getAllByRole('link',{name:/Kembali/})[0]).toHaveAttribute('href',model.back_href);expect(screen.getByRole('button',{name:'Simpan sementara'})).toHaveAttribute('formnovalidate');expect(vi.mocked(fetch).mock.calls.every(([,o])=>!o?.method||o.method==='GET')).toBe(true);
 fireEvent.click(screen.getByRole('button',{name:/Panduan/}));expect(document.querySelector('dialog')).toHaveAttribute('open');expect(document.querySelector('dialog [name]')).toBeNull();fireEvent.click(screen.getByRole('button',{name:'Tutup panduan'}));expect(screen.getByRole('button',{name:/Panduan/})).toHaveFocus();
});
it('forwards raw 13.600 and 0.250 to server, ignores stale preview and defers drawing during Save touch',async()=>{
 let old:((r:Response)=>void)|undefined,latest:((r:Response)=>void)|undefined;let count=0;vi.mocked(fetch).mockImplementation(async(url)=>{if(String(url).endsWith('/pratinjau'))return new Promise<Response>(r=>{if(++count===1)old=r;else latest=r;});return response(String(url).endsWith('/konteks')?context:{...context,formulir:model,redirect:null});});start();const save=await screen.findByRole('button',{name:'Selesaikan penimbangan'});await waitFor(()=>expect(save).toBeEnabled());const f=save.closest('form')!,weight=f.querySelector<HTMLInputElement>('[name=berat_kg]')!;
 fireEvent.input(weight,{target:{value:'13.600'}});await waitFor(()=>expect(old).toBeTypeOf('function'));fireEvent.input(weight,{target:{value:'0.250'}});await waitFor(()=>expect(latest).toBeTypeOf('function'));old!(response({tersedia:true,nilai:{'Berat barang':'ANGKA LAMA'},pembanding:false}));fireEvent.pointerDown(save);latest!(response({tersedia:true,nilai:{'Berat barang':'ANGKA SERVER TERBARU'},pembanding:false}));await new Promise(r=>setTimeout(r,10));expect(screen.queryByText('ANGKA LAMA')).toBeNull();expect(screen.queryByText('ANGKA SERVER TERBARU')).toBeNull();fireEvent(document,new Event('pointercancel',{bubbles:true}));await screen.findByText('ANGKA SERVER TERBARU');expect(screen.getByRole('heading',{name:'Hasil penimbangan'}).nextElementSibling).toHaveClass('fw-preview-row--total');
 const sent=vi.mocked(fetch).mock.calls.filter(([u])=>String(u).endsWith('/pratinjau'));expect(String(sent[0][1]!.body)).toContain('berat_kg=13.600');expect(String(sent[1][1]!.body)).toContain('berat_kg=0.250');expect(sent[1][1]!.headers).toMatchObject({'X-TeraFlow-Scope':'scope-a'});expect(weight.value).toBe('0.250');expect(new FormData(f).get('kunci')).toBe(model.kunci);
});
it('restores Native draft labels without replacing the key, and fails closed on session change',async()=>{
 start();const save=await screen.findByRole('button',{name:'Selesaikan penimbangan'});await waitFor(()=>expect(save).toBeEnabled());const f=save.closest('form')!;(f.elements.namedItem('waktu')as HTMLInputElement).value='2026-12-16T09:12:13.001';(f.elements.namedItem('nomor_acuan')as HTMLInputElement).value='DRAF-UJI';(f.elements.namedItem('kunci')as HTMLInputElement).value='original-offline-key';fireEvent(f,new Event('draf-dipulihkan',{bubbles:true}));await screen.findByText('DRAF-UJI');await screen.findByText('16/12/2026 09:12');expect(new FormData(f).get('kunci')).toBe('original-offline-key');
 vi.mocked(fetch).mockResolvedValue(response({...context,scope:'scope-b'}));fireEvent(document,new Event('visibilitychange'));await screen.findByText('Sesi berubah. Isian tetap disimpan di perangkat.');expect(f.closest('[hidden]')).not.toBeNull();expect(save).toBeDisabled();expect(screen.queryByRole('button',{name:'Hapus tiket'})).toBeNull();
});
it('blocks Save if Native queue initialization fails and offers same-route recovery',async()=>{
 vi.mocked(attachLegacyQueue).mockRejectedValue(new Error('Penyimpanan sintetis gagal'));start();await screen.findByText('Penyimpanan sintetis gagal');expect(screen.getByRole('button',{name:'Selesaikan penimbangan'})).toBeDisabled();expect(screen.getByRole('link',{name:'Buka tampilan lama'})).toHaveAttribute('href',expect.stringContaining('mode=native'));
});
it('does not expose previous-tenant form or initialize its queue',async()=>{
 vi.mocked(fetch).mockImplementation(async(url)=>response(String(url).endsWith('/konteks')?{...context,scope:'other-tenant'}:{...context,formulir:model,redirect:null}));start();await screen.findByText('Sesi berubah. Muat ulang formulir.');expect(screen.queryByText('Pemasok sintetis')).toBeNull();expect(attachLegacyQueue).not.toHaveBeenCalled();
});

it.each(['Selesaikan penimbangan','Simpan sementara'])('refreshes preview after Native rejection and correction for %s',async(action)=>{
 const previewBodies:string[]=[];
 vi.mocked(fetch).mockImplementation(async(url,options)=>{
  if(String(url).endsWith('/pratinjau')){
   const body=String(options?.body);previewBodies.push(body);
   return response({tersedia:true,nilai:{'Berat barang':body.includes('berat_kg=5100')?'HASIL KOREKSI':'HASIL AWAL'},pembanding:false});
  }
  return response(String(url).endsWith('/konteks')?context:{...context,formulir:model,redirect:null});
 });
 // Native makes the form inert until a server rejection returns it for correction.
 vi.mocked(attachLegacyQueue).mockImplementation(async f=>{f.addEventListener('submit',e=>{e.preventDefault();f.inert=true;});});
 start();const save=await screen.findByRole('button',{name:action});await waitFor(()=>expect(save).toBeEnabled());
 const f=save.closest('form')!,weight=f.querySelector<HTMLInputElement>('[name=berat_kg]')!;
 fireEvent.input(weight,{target:{value:'5000'}});await screen.findByText('HASIL AWAL');
 fireEvent.submit(f,{submitter:save});expect(f.inert).toBe(true);
 // Even programmatic field/connection events must not reopen a pending submission.
 fireEvent.input(weight,{target:{value:'5050'}});fireEvent(window,new Event('online'));
 await new Promise(r=>setTimeout(r,500));expect(previewBodies).toHaveLength(1);
 f.inert=false;
 fireEvent.input(weight,{target:{value:'5100'}});
 await screen.findByText('HASIL KOREKSI');
 expect(previewBodies).toHaveLength(2);expect(previewBodies[1]).toContain('berat_kg=5100');
 expect(new FormData(f).get('kunci')).toBe(model.kunci);expect(screen.queryByText('HASIL AWAL')).toBeNull();
});

it('renders the stored customer and explicit custody labels for inbound Jasa without supplier wording',async()=>{
 vi.mocked(fetch).mockImplementation(async(url)=>response(String(url).endsWith('/konteks')?context:{...context,formulir:{...model,jasa:true,pihak:'Pemilik pelanggan B'},redirect:null}));
 start();const save=await screen.findByRole('button',{name:'Selesaikan penimbangan'});await waitFor(()=>expect(save).toBeEnabled());
 expect(document.querySelector('.tk-context strong')).toHaveTextContent('JASA — titipan pelanggan');expect(screen.getByText('Pemilik barang')).toBeVisible();expect(screen.getByText('Pemilik pelanggan B')).toBeVisible();expect(screen.getByText('Sopir')).toBeVisible();expect(screen.queryByText('Pemasok sintetis')).toBeNull();expect(screen.queryByText('Nota supplier')).toBeNull();expect(screen.getByText('Dokumen titipan')).toBeVisible();
 expect(new FormData(save.closest('form')!).get('kunci')).toBe(model.kunci);expect(new FormData(save.closest('form')!).has('pelanggan_id')).toBe(false);
});

it('free weighing keeps manual tara and Native field set without supplier documents or custody labels',async()=>{
 vi.mocked(fetch).mockImplementation(async(url)=>response(String(url).endsWith('/konteks')?context:{...context,formulir:{...model,arah:'BEBAS',nama:'Timbang Bebas',pihak:'Pemilik bebas sintetis'},redirect:null}));
 start();const save=await screen.findByRole('button',{name:'Selesaikan penimbangan'});await waitFor(()=>expect(save).toBeEnabled());
 expect(document.querySelector('.tk-context')).toHaveTextContent('Timbang Bebas · Jasa timbang bebas');expect(screen.getByText('Pemilik bebas sintetis')).toBeVisible();expect(screen.getByText('Sopir')).toBeVisible();expect(screen.getByText('Timbang pertama · bermuatan')).toBeVisible();expect(screen.getByLabelText(/Berat truk kosong/)).toBeVisible();
 expect(screen.queryByText('Nota supplier')).toBeNull();expect(screen.queryByText('Dokumen titipan')).toBeNull();expect(screen.queryByText('JASA — titipan pelanggan')).toBeNull();
 const f=save.closest('form')!;expect(new FormData(f).has('berat_acuan_kg')).toBe(false);expect(new FormData(f).has('nomor_acuan')).toBe(false);expect(new FormData(f).get('tara_per_karung_kg')).toBe('0.0000');expect(new FormData(f).get('kunci')).toBe(model.kunci);
 fireEvent(f,new Event('draf-dipulihkan',{bubbles:true}));expect(screen.getByRole('button',{name:'Selesaikan penimbangan'})).toBeEnabled();
});


it('manual Transfer uses frozen route and exact Native field set with no supplier document',async()=>{
 const transfer={...model,arah:'TRANSFER',nama:'Transfer internal',pihak:'Internal',transfer:{asal:'Gudang asal tersimpan',tujuan:'Silo tujuan tersimpan'}};
 vi.mocked(fetch).mockImplementation(async(url)=>response(String(url).endsWith('/konteks')?context:{...context,formulir:transfer,redirect:null}));
 start();const save=await screen.findByRole('button',{name:'Selesaikan penimbangan'});await waitFor(()=>expect(save).toBeEnabled());
 expect(screen.getByRole('region',{name:'Lintasan transfer tersimpan'})).toHaveTextContent('Gudang asal tersimpan');expect(screen.getByText('Silo tujuan tersimpan')).toBeVisible();
 expect(screen.getByText('Timbang pertama · bermuatan')).toBeVisible();expect(screen.getByLabelText(/Berat truk kosong/)).toHaveValue('');
 const f=save.closest('form')!;expect([...new FormData(f).keys()]).toEqual(['kunci','berat_kg','waktu','jumlah_karung','tara_per_karung_kg','catatan']);
 expect(new FormData(f).get('kunci')).toBe(model.kunci);expect(new FormData(f).get('tara_per_karung_kg')).toBe('0.0000');
 expect(screen.queryByText('Nota supplier')).toBeNull();expect(screen.queryByText('Dokumen titipan')).toBeNull();expect(f.querySelector('[name=transfer_tujuan]')).toBeNull();
 fireEvent(f,new Event('draf-dipulihkan',{bubbles:true}));expect(save).toBeEnabled();expect(attachLegacyQueue).toHaveBeenCalledTimes(1);
});
it.each([undefined,{asal:'',tujuan:'Gudang'}, {asal:'Gudang',tujuan:null}])('rejects incomplete Transfer presentation before queue initialization: %s',async(transfer)=>{
 vi.mocked(fetch).mockImplementation(async(url)=>response(String(url).endsWith('/konteks')?context:{...context,formulir:{...model,arah:'TRANSFER',transfer},redirect:null}));
 start();await screen.findByText('Formulir tidak sesuai.');expect(attachLegacyQueue).not.toHaveBeenCalled();expect(screen.getByRole('link',{name:'Buka tampilan lama'})).toHaveAttribute('href',expect.stringContaining('mode=native'));
});

it.each(['RETUR_MASUK','RETUR_KELUAR'])('manual %s keeps Native direction, document and zero-tare field set',async(arah)=>{
 const incoming=arah==='RETUR_MASUK';
 vi.mocked(fetch).mockImplementation(async(url,opts)=>String(url).endsWith('/pratinjau')?response({tersedia:true,nilai:{'Berat barang':'10.000 kg','Potongan tara':'0 kg'},pembanding:true}):response(String(url).endsWith('/konteks')?context:{...context,formulir:{...model,arah,nama:incoming?'Retur dari Pelanggan':'Retur ke Supplier',pihak:incoming?'Pelanggan terpilih':'Supplier terpilih'},redirect:null}));
 start();const save=await screen.findByRole('button',{name:'Selesaikan penimbangan'});await waitFor(()=>expect(save).toBeEnabled());const f=save.closest('form')!;
 expect(screen.getByText(incoming?'Sebelum bongkar':'Sebelum muat')).toBeVisible();expect(screen.getByText(incoming?'Setelah bongkar':'Setelah muat')).toBeVisible();expect(screen.getByText('Timbang pertama · '+(incoming?'bermuatan':'kosong'))).toBeVisible();
 expect(screen.getByText(incoming?'Pelanggan terpilih':'Supplier terpilih')).toBeVisible();expect(screen.getByLabelText(incoming?/Berat truk kosong/:/Berat truk bermuatan/)).toHaveValue('');
 expect([...new FormData(f).keys()]).toEqual(['kunci','berat_kg','waktu','jumlah_karung','nomor_acuan','berat_acuan_kg','catatan']);expect(f.querySelector('[name=tara_per_karung_kg]')).toBeNull();expect(f.querySelector('[name=pelanggan_id]')).toBeNull();expect(f.querySelector('[name=supplier_id]')).toBeNull();expect(new FormData(f).get('kunci')).toBe(model.kunci);
 expect(screen.getByText(/Retur tanpa potongan tara/)).toBeVisible();expect(screen.getByText('Surat jalan')).toBeVisible();expect(screen.queryByText('Nota supplier')).toBeNull();
 fireEvent.input(f.querySelector('[name=berat_kg]')!,{target:{value:incoming?'5000':'15000'}});await screen.findByText('10.000 kg');
 const request=vi.mocked(fetch).mock.calls.find(([u])=>String(u).endsWith('/pratinjau'))!;expect(String(request[1]!.body)).not.toContain('tara_per_karung_kg');
 fireEvent.click(screen.getByRole('button',{name:/Panduan/}));expect(document.querySelector('dialog')).toHaveTextContent(incoming?'kosong setelah selesai bongkar':'bermuatan setelah selesai muat');expect(document.querySelector('dialog')).toHaveTextContent('Retur tidak memakai potongan tara kemasan.');
});
it.each(['RETUR_MASUK','RETUR_KELUAR'])('rejects custody or transfer metadata in manual %s before queue initialization',async(arah)=>{
 vi.mocked(fetch).mockImplementation(async(url)=>response(String(url).endsWith('/konteks')?context:{...context,formulir:{...model,arah,jasa:true},redirect:null}));
 start();await screen.findByText('Formulir tidak sesuai.');expect(attachLegacyQueue).not.toHaveBeenCalled();
});
