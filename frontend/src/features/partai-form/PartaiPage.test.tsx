import {afterEach,expect,it,vi} from 'vitest';
import {cleanup,render,fireEvent,screen} from '@testing-library/react';
import {bindWeightRows,PartaiForm} from './PartaiPage';
import type {Answer} from '../../api/partai-form';
vi.mock('../barang-masuk/legacyQueue',()=>({attachLegacyQueue:vi.fn(async()=>{})}));
afterEach(cleanup);
const data={contract:1,scope:'synthetic',akun:'1',versi:'test',formulir:{jenis_kode:'GABAH_KERING',nama:'Gabah Kering',kunci:'same-key',pihak_label:'Supplier',pihak:[{id:'7',nama:'Pemasok sintetis',kelompok:'Sering datang'}],action:'/timbangan/partai/GABAH_KERING/baru',back_href:'/timbangan/pilih/MASUK?partai=1',ticket:null}} as Answer;
it('restores multiple rows synchronously using the Native click-until-count loop and preserves raw decimals',()=>{
 const host=document.createElement('div');host.innerHTML='<form><div id="berat-daftar"><div class="berat-baris"><label data-nomor></label><input name="berat_kg" value="12,345"/></div></div><button type="button" id="tambah-berat">+</button></form>';
 const form=host.querySelector('form')!,unbind=bindWeightRows(form,2);let clicks=0;
 while(form.querySelectorAll('[name=berat_kg]').length<3){form.querySelector<HTMLButtonElement>('#tambah-berat')!.click();if(++clicks>3)throw Error('Native restore blocked');}
 const fields=form.querySelectorAll<HTMLInputElement>('[name=berat_kg]');expect([...fields].map(i=>i.value)).toEqual(['12,345','','']);
 fields[1].value='0.250';fields[2].value='';form.dispatchEvent(new Event('draf-dipulihkan'));
 expect([...form.querySelectorAll('[data-nomor]')].map(n=>n.textContent)).toEqual(['03','04','05']);expect(new FormData(form).getAll('berat_kg')).toEqual(['12,345','0.250','']);unbind();
});
it('posts raw values, same key and Native temporary/closing submitter names without client totals',()=>{
 const {container,rerender}=render(<PartaiForm data={data} denied={false}/>);
 const f=container.querySelector<HTMLFormElement>('form[data-simpan-luring]')!;
 expect(f.getAttribute('action')).toBe(data.formulir!.action);expect((f.querySelector('[name=kunci]') as HTMLInputElement).value).toBe('same-key');
 fireEvent.change(f.querySelector('[name=berat_kg]')!,{target:{value:'0.250'}});
 expect(new FormData(f).get('berat_kg')).toBe('0.250');expect(f.querySelector('[data-berat]')).toBeNull();
 expect(screen.getByRole('button',{name:'Simpan sementara'}).getAttribute('name')).toBe('aksi');expect(screen.getByRole('button',{name:'Simpan sementara'}).hasAttribute('formnovalidate')).toBe(true);
 expect(screen.getByRole('button',{name:'Timbang selesai'}).getAttribute('value')).toBe('selesai');
 const restored=f.querySelector<HTMLInputElement>('[name=kunci]')!;restored.value='restored-draft-key';rerender(<PartaiForm data={data} denied={true}/>);expect(restored.value).toBe('restored-draft-key');
 expect(f.querySelector('[name=jumlah_karung]')?.hasAttribute('required')).toBe(true);expect(container.textContent).not.toContain('Nomor perkiraan');
});
it('renders stored total and complete history without recomputing, with supplier locked',()=>{
 const current=structuredClone(data);current.formulir!.ticket={id:3,kode:'MSK-SYNTHETIC',pihak:'Pemasok tersimpan',total:'99,999',jumlah_karung:'2',detail_href:'/timbangan/transaksi/3',langkah:[{urutan:1,berat:'0,25',waktu:'08:00',hapus_action:null}]};current.formulir!.action='/timbangan/partai/3';
 const {container}=render(<PartaiForm data={current} denied={false}/>);
 expect(screen.getByText('99,999')).toBeTruthy();expect(screen.getByText('Pemasok tersimpan')).toBeTruthy();expect(container.querySelector('[name=supplier_id]')).toBeNull();expect(screen.queryByRole('button',{name:'Hapus'})).toBeNull();expect(screen.getByText('02')).toBeTruthy();
});
