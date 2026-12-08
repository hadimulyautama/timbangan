import {describe,it,expect} from 'vitest';
import {filters,query,kg,unique,detail,rememberReturn,type Page,type Ticket} from './antrean';
describe('list contract',()=>{
 it('retains valid sizes and normalizes invalid navigation',()=>{for(const n of [10,20,50,100])expect(filters(new URLSearchParams('batas='+n)).size).toBe(n);for(const n of ['40','0','NaN','-1'])expect(filters(new URLSearchParams('batas='+n)).size).toBe(20);expect(filters(new URLSearchParams('halaman=-1')).page).toBe(1);expect(filters(new URLSearchParams('halaman=1.2')).page).toBe(1);});
 it('formats only display, with precise cents',()=>{for(const [raw,out] of [['0','0,00 kg'],['0.01','0,01 kg'],['0.009','0,01 kg'],['1000.005','1.000,01 kg'],['99999999999.999','100.000.000.000,00 kg']])expect(kg(raw)).toBe(out);expect(kg('NaN')).toBe('—');});
 it('preserves filter and selected batch for native detail return',()=>{const f=filters(new URLSearchParams('q=a%26b&batas=50&halaman=2'));expect(query(f).get('q')).toBe('a&b');const url=new URL(detail({id:5} as Ticket,f,3),'http://uji');expect(url.pathname).toBe('/timbangan/partai/5');expect(url.searchParams.get('kembali')).toContain('halaman=3');});
 it('remembers only the selected batch in the current history entry',()=>{const state={key:'router-key',idx:2};history.replaceState(state,'','/timbangan/tiket?tab=partai');rememberReturn({id:25} as Ticket,filters(new URLSearchParams()),2);expect(location.search).toContain('halaman=2');expect(location.search).toContain('posisi=25');expect(history.state).toEqual(state);});
 it('deduplicates repeated rows without changing first-seen order',()=>{const p=(ids:number[])=>({halaman:1,baris:ids.map(id=>({id}))}) as Page;expect(unique([p([1,2]),p([2,3])]).map(t=>t.ticket.id)).toEqual([1,2,3]);});
});
