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
