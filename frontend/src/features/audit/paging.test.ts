import {afterEach,expect,it,vi} from 'vitest';
import {canonical,checkAppend,params,preferenceKey} from './paging';
import {fixture} from './audit.fixture';
afterEach(()=>{localStorage.clear();vi.restoreAllMocks();});
it('accepts only bounded sizes, URL last value wins over a scope-specific preference',()=>{
 localStorage.setItem(preferenceKey('scope-a'),'50');
 expect(params('', 'scope-a').get('per_halaman')).toBe('50');expect(params('', 'scope-b').get('per_halaman')).toBe('20');
 for(const n of [10,20,50,100])expect(params('?per_halaman='+n,'scope-a').get('per_halaman')).toBe(String(n));
 expect(params('?per_halaman=all','scope-a').get('per_halaman')).toBe('20');
 expect(params('?per_halaman=100&per_halaman=10&hal=-1&cari=A%26B').toString()).toBe('hal=1&per_halaman=10&cari=A%26B');
});
it('preserves canonical filters and size in the page URL',()=>{const p=canonical(fixture(),2);expect(p.get('hal')).toBe('2');expect(p.get('per_halaman')).toBe('20');expect(p.get('cari')).toBe('SINTETIS & B');});
it.each(['scope','total','page','overlap','filter','version'])('refuses mobile append after %s changes',kind=>{
 const first=fixture(),next=structuredClone(first);next.halaman=2;next.baris=next.baris.map(r=>({...r,id:r.id+1}));
 if(kind==='scope')next.scope='scope-b';if(kind==='total')next.total++;if(kind==='page')next.halaman=3;if(kind==='overlap')next.baris[0].id=first.baris[0].id;if(kind==='filter')next.filter.cari='different';if(kind==='version')next.versi='other';
 expect(()=>checkAppend(first,first,next,new Set(first.baris.map(r=>r.id)))).toThrow('berubah');
});
it('accepts a following same-scope immutable audit page without merging equal-looking IDs',()=>{const first=fixture(),next=structuredClone(first);next.halaman=2;next.baris[0].id++;expect(()=>checkAppend(first,first,next,new Set(first.baris.map(r=>r.id)))).not.toThrow();});
