import {afterEach,it,expect,vi} from 'vitest';
import {render,screen,cleanup} from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import {readFileSync} from 'node:fs';
import {URL as NodeURL} from 'node:url';
import {ShippingDetail} from './ShippingDetail';
const stored=JSON.parse(readFileSync(new NodeURL('../../../../tests/fixtures/detail_pengiriman.json',import.meta.url),'utf8'));
afterEach(cleanup);
it('shows distinct customer groups, stored kg and a read-only retry with no writer form',async()=>{
 const refresh=vi.fn();render(<ShippingDetail ticket={stored.ticket} zone="Asia/Jakarta" onRefresh={refresh} refreshing={false} panels={{}} onPanel={()=>{}}/>);
 expect(screen.getByRole('heading',{name:stored.ticket.kode})).toBeVisible();
 expect(screen.getAllByText('4.000,00 kg').length).toBeGreaterThan(1);
 expect(screen.getByText(stored.ticket.pengiriman.kelompok[0].pelanggan)).toBeVisible();
 expect(screen.getByText(stored.ticket.pengiriman.kelompok[1].pelanggan)).toBeInTheDocument();
 expect(screen.getAllByText(/Hasil seluruh truk/)).toHaveLength(1);expect(document.querySelector('form')).toBeNull();
 await userEvent.click(screen.getByRole('button',{name:'Perbarui status'}));expect(refresh).toHaveBeenCalledOnce();
});
it('keeps provider failure separate from zero, not-linked or verified',async()=>{
 const t=structuredClone(stored.ticket);t.status_padiflow={state:'unavailable',data:null};
 render(<ShippingDetail ticket={t} zone="Asia/Jakarta" onRefresh={()=>{}} refreshing={false} panels={{}} onPanel={()=>{}}/>);
 expect(screen.getByText('Status PadiFlow belum dapat dibaca')).toBeVisible();expect(screen.getByRole('button',{name:'Coba lagi'})).toBeVisible();
 expect(screen.queryByText('Belum ada pengiriman aktif tertaut')).toBeNull();expect(screen.queryByText('Terverifikasi di PadiFlow')).toBeNull();
 expect(screen.getAllByText('4.000,00 kg').length).toBeGreaterThan(1);
});
it('labels an older stored load without inventing a shipment id',()=>{
 const t=structuredClone(stored.ticket);t.pengiriman.kiriman_id=null;
 render(<ShippingDetail ticket={t} zone="Asia/Jakarta" onRefresh={()=>{}} refreshing={false} panels={{}} onPanel={()=>{}}/>);
 expect(screen.getByText('Snapshot tersimpan · Catatan muat lama')).toBeVisible();
 expect(screen.queryByText(/^Snapshot tersimpan · Kiriman #$/)).toBeNull();
});
