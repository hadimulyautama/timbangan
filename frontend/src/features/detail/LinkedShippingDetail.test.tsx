import {afterEach,it,expect,vi} from 'vitest';
import {render,screen,cleanup} from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import {LinkedShippingDetail} from './LinkedShippingDetail';
import type {LinkedTicket} from '../../api/detail';
const ticket={id:1,kode:'KLR-SINTETIS',nomor_polisi:'W 123 UJ',nama_sopir:'Sopir sintetis',berat_barang_kg:'8000',timbang1_kg:'5000',timbang2_kg:'13040',netto_timbangan_kg:'8040',total_tara_kg:'40',berat_acuan_kg:'10000',selisih_kg:'-2000',jumlah_revisi:0,catatan:null,shipping_cycle:{id:'00000000-0000-4000-8000-000000000001',ticket_id:1,ack:'pending',source_version:'opaque-v1',normative_kg:'10000',groups:[{customer_id:1,customer:'Penerima A',subtotal:'6000',items:[{name:'Beras A',kind:'BERAS',unit:'karung',quantity:'120',bags:120,kg:'6000',order:'OUT-A'}]},{customer_id:2,customer:'Penerima B',subtotal:'4000',items:[{name:'Beras B',kind:'BERAS',unit:'karung',quantity:'80',bags:80,kg:'4000',order:'OUT-B'}]}],binding_label:'Binding tiket PadiFlow terkonfirmasi. ACK acuan tetap langkah sinkronisasi tersendiri.',physical_revision:'0',device:null}} as LinkedTicket;
afterEach(cleanup);
it('separates stored normative10t and physical8t, customers and cycle identity',()=>{
 render(<LinkedShippingDetail ticket={ticket} onRefresh={()=>{}} refreshing={false}/>);
 expect(screen.getAllByText('10.000,00 kg').length).toBeGreaterThan(0);expect(screen.getAllByText('8.000,00 kg').length).toBeGreaterThan(0);
 expect(screen.getByText(ticket.shipping_cycle.id)).toBeVisible();expect(screen.getByText('Penerima A')).toBeVisible();expect(screen.getByText('Penerima B')).toBeInTheDocument();expect(screen.getByText(/snapshot tersimpan/)).toBeVisible();
 expect(document.querySelector('form')).toBeNull();expect(screen.queryByText('Pengiriman selesai')).toBeNull();
});
it.each([['pending','Konfirmasi acuan tertunda'],['missing','Belum ada konfirmasi untuk revisi tiket ini'],['confirmed','Konfirmasi acuan tersimpan diterima']] as const)('renders %s without inventing final shipment or stock status',(ack,text)=>{
 const t=structuredClone(ticket);t.shipping_cycle.ack=ack;render(<LinkedShippingDetail ticket={t} onRefresh={()=>{}} refreshing={false}/>);expect(screen.getByRole('status')).toHaveTextContent(text);expect(screen.queryByText('Stok telah diterima')).toBeNull();
});
it('refresh invokes only its read callback and never exposes a submit form',async()=>{
 const read=vi.fn();render(<LinkedShippingDetail ticket={ticket} onRefresh={read} refreshing={false}/>);await userEvent.click(screen.getByRole('button',{name:'Perbarui status baca'}));expect(read).toHaveBeenCalledOnce();expect(document.querySelector('form')).toBeNull();
});
