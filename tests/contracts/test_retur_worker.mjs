import test from 'node:test';
import assert from 'node:assert/strict';
import vm from 'node:vm';
import fs from 'node:fs';
test('React Retur caches authorized Native recovery HTML, not JSON or entered fields',async()=>{
 const data=new Map(),fetches=[];
 const caches={open:async(name)=>{if(!data.has(name))data.set(name,new Map());return {match:async(k)=>data.get(name).get(k)?.clone(),put:async(k,r)=>{data.get(name).set(k,r.clone());}};},keys:async()=>[...data.keys()],delete:async()=>true};
 const ctx=vm.createContext({URL,Response,AbortController,setTimeout,clearTimeout,caches,self:{location:{href:'https://synthetic.invalid/timbangan/sw.js?v=142'},addEventListener:()=>{}},fetch:async(url,init)=>{fetches.push(url);assert.equal(init.credentials,'same-origin');return new Response('<html data-versi="142"><body data-akun-id="7"><form data-simpan-luring><input name="berat_kg"></form></body></html>',{headers:{'Content-Type':'text/html'}});}});
 vm.runInContext(fs.readFileSync(new URL('../../app/timbangan/static/sw.js',import.meta.url),'utf8'),ctx);
 ctx.reply=new Response('<div id="root"></div>',{headers:{'Content-Type':'text/html','X-TeraFlow-Frontend':'react-retur-masuk-v1'}});
 await vm.runInContext("simpanFormServer(reply,new URL('https://synthetic.invalid/timbangan/timbang/RETUR_PELANGGAN'))",ctx);
 assert.deepEqual(fetches,['https://synthetic.invalid/timbangan/timbang/RETUR_PELANGGAN?mode=native']);
 const raw=await data.get('timbangan-v142-form-7').get('https://synthetic.invalid/timbangan/timbang/RETUR_PELANGGAN').text();assert.match(raw,/data-simpan-luring/);assert.doesNotMatch(raw,/id="root"|13600/);
 await vm.runInContext("simpanFormServer(reply,new URL('https://synthetic.invalid/timbangan/pilih/KELUAR'))",ctx);
 assert.equal(fetches.length,1);
});

test('React Retur Keluar caches authorized Native recovery HTML, not JSON or entered fields',async()=>{
 const data=new Map(),fetches=[];
 const caches={open:async(name)=>{if(!data.has(name))data.set(name,new Map());return {match:async(k)=>data.get(name).get(k)?.clone(),put:async(k,r)=>{data.get(name).set(k,r.clone());}};},keys:async()=>[...data.keys()],delete:async()=>true};
 const ctx=vm.createContext({URL,Response,AbortController,setTimeout,clearTimeout,caches,self:{location:{href:'https://synthetic.invalid/timbangan/sw.js?v=142'},addEventListener:()=>{}},fetch:async(url,init)=>{fetches.push(url);assert.equal(init.credentials,'same-origin');return new Response('<html data-versi="142"><body data-akun-id="7"><form data-simpan-luring><input name="berat_kg"></form></body></html>',{headers:{'Content-Type':'text/html'}});}});
 vm.runInContext(fs.readFileSync(new URL('../../app/timbangan/static/sw.js',import.meta.url),'utf8'),ctx);
 ctx.reply=new Response('<div id="root"></div>',{headers:{'Content-Type':'text/html','X-TeraFlow-Frontend':'react-retur-keluar-v1'}});
 await vm.runInContext("simpanFormServer(reply,new URL('https://synthetic.invalid/timbangan/timbang/RETUR_SUPPLIER'))",ctx);
 assert.deepEqual(fetches,['https://synthetic.invalid/timbangan/timbang/RETUR_SUPPLIER?mode=native']);
 const raw=await data.get('timbangan-v142-form-7').get('https://synthetic.invalid/timbangan/timbang/RETUR_SUPPLIER').text();assert.match(raw,/data-simpan-luring/);assert.doesNotMatch(raw,/id="root"|13600/);
 await vm.runInContext("simpanFormServer(reply,new URL('https://synthetic.invalid/timbangan/pilih/KELUAR'))",ctx);
 assert.equal(fetches.length,1);
});
