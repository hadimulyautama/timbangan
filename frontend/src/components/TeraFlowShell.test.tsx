import {beforeEach,afterEach,expect,it} from 'vitest';
import {render,screen,cleanup,fireEvent} from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import {TeraFlowShell,sidebarWidth} from './TeraFlowShell';
const context={nama:'Admin sintetis',peran:'Admin',navigasi:[{href:'/timbangan/',label:'Beranda'},{href:'/timbangan/tiket',label:'Tiket Aktif'},{href:'/timbangan/laporan',label:'Laporan'},{href:'/timbangan/pengaturan',label:'Pengaturan'},{href:'https://untrusted.invalid/',label:'Eksternal'}]};
function open(ctx=context){return render(<TeraFlowShell context={ctx} activePath="/timbangan/laporan" title="Laporan & Pemeriksaan" subtitle="Rekap timbang"><main>Isi React</main></TeraFlowShell>);}
beforeEach(()=>{localStorage.clear();document.body.className='';document.documentElement.removeAttribute('style');});
afterEach(cleanup);
it('uses canonical destinations and server-permitted navigation, not a second menu',()=>{
 open({...context,navigasi:context.navigasi.filter(n=>n.href!=='/timbangan/laporan')});
 expect(document.querySelector('.bawah')).toBeInTheDocument();
 expect(document.querySelector('.desktop-nav,.topbar,.bottom-nav')).toBeNull();
 expect(document.querySelector('.bawah a[href="/timbangan/laporan"]')).toBeNull();
 expect(document.querySelector('a[href^="https://untrusted"]')).toBeNull();
 expect(screen.getByText('Isi React')).toBeVisible();
});
it('uses the same appearance key as native and changes no business storage',async()=>{
 localStorage.setItem('pd.tema.timbang','dark');open();
 expect(document.body).not.toHaveClass('terik');
 await userEvent.click(screen.getByRole('button',{name:'Aktifkan mode terang'}));
 expect(document.body).toHaveClass('terik');
 expect(localStorage.getItem('pd.tema.timbang')).toBe('light');
 expect(Object.keys(localStorage)).toEqual(['pd.tema.timbang']);
});
it('preserves sidebar width, bounds and keyboard adjustment across remount',()=>{
 expect(sidebarWidth(null)).toBe(226);expect(sidebarWidth('NaN')).toBe(226);
 expect(sidebarWidth('100')).toBe(220);expect(sidebarWidth('999')).toBe(420);
 localStorage.setItem('hmu.sidebar.lebar.timbangan','300');open();
 const handle=screen.getByRole('separator',{name:'Ubah lebar sidebar'});
 fireEvent.keyDown(handle,{key:'ArrowRight'});
 expect(handle).toHaveAttribute('aria-valuenow','316');
 expect(localStorage.getItem('hmu.sidebar.lebar.timbangan')).toBe('316');
});
it('closes drawer and restores trigger focus on Escape, and closes on pageshow',async()=>{
 open();const trigger=screen.getByRole('button',{name:'Buka menu'});
 await userEvent.click(trigger);expect(trigger).toHaveAttribute('aria-expanded','true');
 expect(document.querySelector('.bingkai')).toHaveProperty('inert',true);
 fireEvent.keyDown(document.getElementById('menu-timbang')!,{key:'Escape'});
 expect(trigger).toHaveAttribute('aria-expanded','false');expect(trigger).toHaveFocus();
 await userEvent.click(trigger);fireEvent(window,new Event('pageshow'));
 expect(trigger).toHaveAttribute('aria-expanded','false');expect(document.querySelector('.bingkai')).toHaveProperty('inert',false);
});

it('leaves existing routes without an extra mobile back and keeps their breadcrumb',()=>{open();expect(document.querySelector('.pd-back-mobile')).toBeNull();expect(document.querySelector('.pd-desktop-back')).toHaveAttribute('href','/timbangan/');expect(document.querySelectorAll('.nav-rantai li')).toHaveLength(2);});
it('keeps Native history body layout and leaves settings unchanged',()=>{
 const view=render(<TeraFlowShell context={context} activePath="/timbangan/transaksi" title="Riwayat Timbang" subtitle="Sintetis"><main>Riwayat</main></TeraFlowShell>);
 expect(document.body).toHaveClass('tf-pos');
 view.rerender(<TeraFlowShell context={context} activePath="/timbangan/pengaturan" title="Pengaturan" subtitle="Sintetis"><main>Pengaturan</main></TeraFlowShell>);
 expect(document.body).not.toHaveClass('tf-pos');
 view.rerender(<TeraFlowShell context={context} activePath="/timbangan/tiket" title="Tiket Aktif" subtitle="Sintetis"><main>Tiket</main></TeraFlowShell>);
 expect(document.body).toHaveClass('tf-pos');
});
it('supports the Native account parent without a second header',()=>{render(<TeraFlowShell context={context} activePath="/timbangan/pengaturan" title="Pengaturan" subtitle="Synthetic" backHref="/timbangan/pengaturan" backLabel="Pengaturan" breadcrumbItems={[{label:'Beranda',href:'/timbangan/'},{label:'Pengaturan',href:'/timbangan/pengaturan'},{label:'Akun saya'}]}><main>Akun</main></TeraFlowShell>);expect(document.querySelectorAll('header.bar')).toHaveLength(1);expect(screen.getByRole('link',{name:/^Kembali$/})).toHaveAttribute('href','/timbangan/pengaturan');expect(screen.getByRole('link',{name:'Kembali ke Pengaturan'})).toHaveAttribute('href','/timbangan/pengaturan');expect(document.querySelectorAll('.nav-rantai li')).toHaveLength(3);});

it('uses the canonical detail frame without the POS-only content spacing',()=>{
 render(<TeraFlowShell context={context} activePath="/timbangan/transaksi" pageKind="detail" title="Detail tiket Transfer Internal" subtitle="TRF-SYN" backHref="/timbangan/"><main className="isi">Detail sintetis</main></TeraFlowShell>);
 expect(document.body).not.toHaveClass('tf-pos');expect(document.querySelector('.bingkai')).toHaveClass('dk-bingkai');expect(document.querySelectorAll('#menu-timbang')).toHaveLength(1);expect(screen.getByRole('link',{name:'Kembali ke Beranda'})).toHaveAttribute('href','/timbangan/');
});
