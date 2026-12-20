import {afterEach,it,expect,vi} from 'vitest';
import {render,screen,cleanup} from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import {LinkedPkDetail} from './LinkedPkDetail';
import {TransferDetail} from './TransferDetail';
import type {LinkedPkTicket} from '../../api/detail';
const ticket={id:5,kode:'TRF-SINTETIS',tanggal:'2026-12-20',arah:'TRANSFER',status_tiket:'SELESAI',status_transaksi:'AKTIF',nomor_polisi:'W 123 UJ',nama_sopir:'Sopir sintetis',timbang1_kg:'15000',timbang2_kg:'5000',berat_bermuatan_kg:'15000',berat_kosong_kg:'5000',netto_timbangan_kg:'10000',total_tara_kg:'50',tara_lain_kg:'0',berat_barang_kg:'9950',status_kontrol:'TANPA_KONTROL',muatan:[],cetak:[],catatan:null,transfer:{lintasan:'Gudang 1 → Gudang 2',terstruktur:true,kemasan:'50',karung:200,perangkat_kode:'P1',petugas1:null,petugas2:null,petugas_cetak:[],padi_href:null,audit_href:null},linked_pk:{journey_id:91,ticket_id:5,sync_status:'tertunda',source_kg:'10000',items:[{lot:'LOT-A',kg:'6000'},{lot:'LOT-B',kg:'4000'}],padi_href:'https://example.invalid/transfer-bertahap?pengiriman=91'}} as unknown as LinkedPkTicket;
const props={zone:'Asia/Jakarta',panels:{perhitungan:true,jejak:true},onPanel:()=>{},onRefresh:()=>{},refreshing:false};
afterEach(cleanup);
it('shows linked journey, original physical mass and source lots without claiming unbound',()=>{
 render(<LinkedPkDetail {...props} ticket={ticket}/>);expect(screen.getByRole('heading',{name:'Perjalanan PK #91'})).toBeVisible();expect(screen.queryByText('Tidak ada transfer tertaut')).toBeNull();expect(screen.getAllByText('9.950,00 kg').length).toBeGreaterThan(0);expect(screen.getByText(/LOT-A/)).toBeVisible();expect(screen.getByRole('status')).toHaveTextContent('Menunggu penyelesaian otomatis');expect(document.querySelector('form')).toBeNull();
});
it.each([['menunggu_admin','Selisih perlu pemeriksaan Admin'],['selesai','Transfer selesai · stok telah tercatat']] as const)('retains stored %s status without a live stock claim',(sync_status,label)=>{
 const t=structuredClone(ticket);t.linked_pk.sync_status=sync_status;render(<LinkedPkDetail {...props} ticket={t}/>);expect(screen.getByRole('status')).toHaveTextContent(label);expect(screen.getByText(/status terakhir tersimpan/)).toBeVisible();
});
it('shows open, missing source and no second reading without inventing zero or completion',()=>{
 const t=structuredClone(ticket);t.status_tiket='TERBUKA';t.timbang2_kg=null;t.berat_barang_kg=null;t.linked_pk.source_kg=null;t.linked_pk.items=[];t.linked_pk.sync_status=null;render(<LinkedPkDetail {...props} ticket={t}/>);expect(screen.getByRole('status')).toHaveTextContent('Menunggu timbang kedua');expect(screen.getByText('Rincian lot asal belum tersedia.')).toBeVisible();expect(screen.getAllByText('Belum tersedia').length).toBeGreaterThan(0);expect(screen.queryByText('Transfer selesai · stok telah tercatat')).toBeNull();
});
it('keeps void results historical and does not offer a stock writer',()=>{
 const t=structuredClone(ticket);t.status_transaksi='VOID';t.void_alasan='Pembatalan sintetis';render(<LinkedPkDetail {...props} ticket={t}/>);expect(screen.getByText(/Nilai historis sebelum pembatalan/)).toBeVisible();expect(screen.getByText('Hasil akhir belum tersedia')).toBeVisible();expect(document.querySelector('form')).toBeNull();
});
it('refresh uses only read callback and manual transfer still has its original disclaimer',async()=>{
 const read=vi.fn();const view=render(<LinkedPkDetail {...props} ticket={ticket} onRefresh={read}/>);await userEvent.click(screen.getByRole('button',{name:'Perbarui status baca'}));expect(read).toHaveBeenCalledOnce();view.unmount();render(<TransferDetail ticket={ticket} zone={props.zone} panels={{}} onPanel={()=>{}}/>);expect(screen.getByText('Tidak ada transfer tertaut')).toBeVisible();
});
