import {afterEach,beforeEach,expect,it,vi} from 'vitest';
import {act,cleanup,fireEvent,render,screen,waitFor} from '@testing-library/react';
import {BrowserRouter} from 'react-router-dom';
import {QueryClient,QueryClientProvider} from '@tanstack/react-query';
import {HistoryApp} from './HistoryApp';
import {historyBody,historyRow} from './fixtures';
import type {HistoryResponse} from '../../api/riwayat';
let client:QueryClient;
const response=(v:unknown,status=200)=>new Response(JSON.stringify(v),{status,headers:{'content-type':'application/json'}});
function setup(body:HistoryResponse=historyBody){
 vi.stubGlobal('fetch',vi.fn().mockImplementation(async input=>String(input).includes('/antrean/konteks')?response(historyBody):String(input).includes('/keadaan')?response({n:'synthetic-marker'}):response(body)));
 client=new QueryClient({defaultOptions:{queries:{retry:false,gcTime:0}}});
 render(<QueryClientProvider client={client}><BrowserRouter basename="/timbangan"><HistoryApp/></BrowserRouter></QueryClientProvider>);
}
const reads=()=>vi.mocked(fetch).mock.calls.filter(([u])=>String(u).includes('/api/v1/riwayat?'));
beforeEach(()=>{history.replaceState({},'','/timbangan/transaksi');localStorage.clear();});
afterEach(()=>{cleanup();client?.clear();vi.unstubAllGlobals();});
it('uses the canonical shell, Native row classes and exactly one visible Filter/Panduan',async()=>{
 setup();await screen.findByText('Pihak Sintetis');
 expect(document.querySelectorAll('#menu-timbang')).toHaveLength(1);expect(document.querySelector('#menu-timbang a[aria-current=page]')).toHaveAttribute('href','/timbangan/transaksi');
 expect(document.querySelector('.bingkai')).toHaveClass('lebar');expect(document.body).toHaveClass('tf-riwayat');
 expect(screen.getAllByRole('button',{name:/^Filter/})).toHaveLength(1);
 expect(screen.getAllByText(/Panduan riwayat timbang/)).toHaveLength(1);
 expect(document.querySelector('.rh-item')).toHaveAttribute('data-riwayat-id','51');
 expect(screen.getByText('Kontrol: Perlu pemeriksaan')).toBeVisible();expect(screen.getByText('Pemeriksaan dibuka')).toBeVisible();
 expect(screen.queryByRole('link',{name:'CSV periode'})).toBeNull();expect(document.querySelector('input[name=transaksi_id]')).toBeNull();
 expect(reads()).toHaveLength(1);
});
it('registers the existing versioned service worker for the History entry only',async()=>{
 const original=Object.getOwnPropertyDescriptor(navigator,'serviceWorker'),register=vi.fn().mockResolvedValue(undefined);
 Object.defineProperty(navigator,'serviceWorker',{configurable:true,value:{register}});
 try{setup();await screen.findByText('Pihak Sintetis');await waitFor(()=>expect(register).toHaveBeenCalledWith('/timbangan/sw.js?v=142',{scope:'/timbangan/'}));expect(register).toHaveBeenCalledTimes(1);}
 finally{if(original)Object.defineProperty(navigator,'serviceWorker',original);else Reflect.deleteProperty(navigator,'serviceWorker');}
});
it('retains local detail/print return URLs and CSV period-only behavior',async()=>{
 history.replaceState({},'','/timbangan/transaksi?hal=1&per_halaman=20&cari=Pihak&arah=MASUK');
 setup({...historyBody,can_csv:true,filter:{...historyBody.filter,cari:'Pihak',arah:'MASUK'}});await screen.findByText('Pihak Sintetis');
 const csv=screen.getByRole('link',{name:'CSV periode'});expect(csv).toHaveAttribute('href','/timbangan/ekspor.csv?dari=2026-11-30&sampai=2026-12-13');
 const detail=screen.getByRole('link',{name:'Detail SYN-C1-051'}),back=new URLSearchParams(detail.getAttribute('href')!.split('?')[1]).get('kembali')!;
 expect(back).toContain('/timbangan/transaksi?');expect(new URLSearchParams(back.split('?')[1]).get('cari')).toBe('Pihak');
 expect(screen.getByRole('link',{name:'Cetak'})).toHaveAttribute('href','/timbangan/transaksi/51/cetak?'+new URLSearchParams({kembali:back}));
 expect(vi.mocked(fetch).mock.calls.every(([,init])=>!init?.method||init.method==='GET')).toBe(true);
});
it('shows server-provided cancellation/partial weight state without recomputing it',async()=>{
 setup({...historyBody,rows:[{...historyRow,partai:true,langkah:3,berat_tampil:'20,125',sementara:true,selisih_tampil:null,status_tampil:'Partai terbuka',status_tone:'netral',can_print:false,lanjut:'partai'}]});
 await screen.findByText('Partai terbuka');expect(screen.getByText('Sementara')).toBeVisible();expect(screen.getByText('Partai kecil · 3 kali timbang')).toBeVisible();expect(screen.queryByRole('link',{name:'Cetak'})).toBeNull();
 expect(screen.getByRole('link',{name:'Lanjutkan partai →'}).getAttribute('href')).toMatch(/^\/timbangan\/partai\/51\?/);
});
it('keeps Super Admin bulk POST fields and restricts selection to displayed rows',async()=>{
 setup({...historyBody,can_delete:true});await screen.findByLabelText('Pilih SYN-C1-051');
 const form=document.querySelector<HTMLFormElement>('#form-hapus-massal')!;expect(form).toHaveAttribute('method','post');expect(form).toHaveAttribute('action','/timbangan/transaksi/hapus-massal');
 expect(screen.getByRole('button',{name:'Hapus baris terpilih',hidden:true})).toBeDisabled();
 fireEvent.click(screen.getByLabelText('Pilih SYN-C1-051'));expect(new FormData(form).getAll('transaksi_id')).toEqual(['51']);
 expect(form.querySelector('[name=alasan]')).toHaveAttribute('required');expect(form.querySelector('[name=konfirmasi]')).toHaveAttribute('required');
 fireEvent.submit(form);expect(screen.getByRole('button',{name:'Menghapus…',hidden:true})).toBeDisabled();
 expect(vi.mocked(fetch).mock.calls.every(([,init])=>!init?.method||init.method==='GET')).toBe(true);
});
it('resets server page on filter and size changes while preserving chosen filters',async()=>{
 history.replaceState({},'','/timbangan/transaksi?hal=3&per_halaman=20&cari=Pihak');
 const body={...historyBody,filter:{...historyBody.filter,cari:'Pihak'},pagination:{hal:3,per_halaman:20 as const,total:81,jumlah_halaman:5}};
 setup(body);await screen.findByText('Pihak Sintetis');
 vi.mocked(fetch).mockImplementation(async input=>String(input).includes('/api/v1/riwayat?')?response({...body,pagination:{...body.pagination,hal:1,per_halaman:50,jumlah_halaman:2}}):String(input).includes('/keadaan')?response({n:'synthetic-marker'}):response(historyBody));
 fireEvent.change(screen.getByLabelText('Jumlah data per halaman'),{target:{value:'50'}});
 await waitFor(()=>expect(new URLSearchParams(location.search).get('hal')).toBe('1'));expect(new URLSearchParams(location.search).get('cari')).toBe('Pihak');expect(new URLSearchParams(location.search).get('per_halaman')).toBe('50');
});
it('renders distinguishable empty archive/filter states and the bounded old search link',async()=>{
 setup({...historyBody,rows:[],pagination:{hal:1,per_halaman:20,total:0,jumlah_halaman:1},pencarian_lama:{dari:'2025-11-30',sampai:'2026-11-29',dari_tampil:'30 Nov 2025',sampai_tampil:'29 Nov 2026'}});
 await screen.findByText('Tidak ada transaksi yang cocok');const link=screen.getByRole('link',{name:'Cari 1 tahun sebelumnya'});expect(new URLSearchParams(link.getAttribute('href')!.split('?')[1]).get('dari')).toBe('2025-11-30');
});
it('clears rows and operational controls when the canonical session heartbeat is revoked',async()=>{
 setup({...historyBody,can_csv:true,can_delete:true});await screen.findByLabelText('Pilih SYN-C1-051');
 vi.mocked(fetch).mockImplementation(async input=>String(input).includes('/antrean/konteks')?response({message:'Sesi berakhir'},401):response(historyBody));
 await act(async()=>{await client.refetchQueries({queryKey:['history-context']});});
 await screen.findByRole('link',{name:'Periksa sesi'});expect(screen.queryByText('Pihak Sintetis')).toBeNull();expect(document.querySelector('[name=transaksi_id]')).toBeNull();expect(screen.queryByRole('link',{name:'CSV periode'})).toBeNull();
});
it('does not accept a changed company scope from the heartbeat',async()=>{
 setup();await screen.findByText('Pihak Sintetis');vi.mocked(fetch).mockImplementation(async input=>String(input).includes('/antrean/konteks')?response({...historyBody,scope:'company-two'}):response(historyBody));
 await act(async()=>{await client.refetchQueries({queryKey:['history-context']});});await screen.findByRole('link',{name:'Periksa sesi'});expect(screen.queryByText('Pihak Sintetis')).toBeNull();
});
it('loads only one next mobile batch, blocks while selecting, and retries failure without duplication',async()=>{
 vi.stubGlobal('matchMedia',vi.fn().mockImplementation(q=>({matches:String(q).includes('1199'),media:q,addEventListener:vi.fn(),removeEventListener:vi.fn()})));
 const first={...historyBody,can_delete:true,pagination:{hal:1,per_halaman:20 as const,total:21,jumlah_halaman:2}};
 setup(first);await screen.findByLabelText('Pilih SYN-C1-051');expect(reads()).toHaveLength(1);
 fireEvent.click(screen.getByLabelText('Pilih SYN-C1-051'));expect(screen.getByRole('button',{name:'Muat lagi'})).toBeDisabled();fireEvent.click(screen.getByLabelText('Pilih SYN-C1-051'));
 let failed=false;vi.mocked(fetch).mockImplementation(async input=>{if(String(input).includes('/api/v1/riwayat?')){if(!failed){failed=true;return response({},503);}return response({...first,pagination:{...first.pagination,hal:2},rows:[{...historyRow,id:52,kode:'SYN-C1-052'}]});}return response(historyBody);});
 fireEvent.click(screen.getByRole('button',{name:'Muat lagi'}));await screen.findByText('Riwayat timbang belum dapat dibaca. Coba lagi.');
 const buttons=screen.getAllByRole('button',{name:'Coba lagi'});fireEvent.click(buttons.at(-1)!);await screen.findByLabelText('Pilih SYN-C1-052');
 expect(document.querySelectorAll('[data-riwayat-id="51"]')).toHaveLength(1);expect(document.querySelectorAll('[data-riwayat-id="52"]')).toHaveLength(1);expect(reads()).toHaveLength(3);
});
