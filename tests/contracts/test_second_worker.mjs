import test from 'node:test';
import assert from 'node:assert/strict';
import vm from 'node:vm';
import fs from 'node:fs';
test('second form stores authorized Native recovery, retains Back and never caches JSON or a foreign account',async()=>{
 const data=new Map(),fetches=[];
 const caches={open:async(name)=>{if(!data.has(name))data.set(name,new Map());return {match:async(k)=>data.get(name).get(k)?.clone(),put:async(k,r)=>{data.get(name).set(k,r.clone());}};},keys:async()=>[...data.keys()],delete:async()=>true};
 const ctx=vm.createContext({URL,Response,AbortController,setTimeout,clearTimeout,caches,self:{location:{href:'https://synthetic.invalid/timbangan/sw.js?v=57'},addEventListener:()=>{}},fetch:async(url,init)=>{fetches.push(url);assert.equal(init.credentials,'same-origin');return new Response('<html data-versi="57"><body data-akun-id="7"><form data-simpan-luring><input name="kunci" value="server-key"><input name="berat_kg"></form></body></html>',{headers:{'Content-Type':'text/html'}});}});
 vm.runInContext(fs.readFileSync(new URL('../../app/timbangan/static/sw.js',import.meta.url),'utf8'),ctx);
 ctx.reply=new Response('<div id="root"></div>',{headers:{'Content-Type':'text/html','X-TeraFlow-Frontend':'react-timbang-kedua-v1'}});
 await vm.runInContext("simpanFormServer(reply,new URL('https://synthetic.invalid/timbangan/tiket/7?kembali=%2Ftimbangan%2Ftiket%3Fq%3DUJI'))",ctx);
 assert.deepEqual(fetches,['https://synthetic.invalid/timbangan/tiket/7?kembali=%2Ftimbangan%2Ftiket%3Fq%3DUJI&mode=native']);
 const raw=await data.get('timbangan-v57-form-7').get('https://synthetic.invalid/timbangan/tiket/7').text();assert.match(raw,/data-simpan-luring/);assert.doesNotMatch(raw,/id="root"|13600/);
 ctx.json=new Response(JSON.stringify({scope:'foreign',formulir:{berat_kg:'13600'}}),{headers:{'Content-Type':'application/json'}});
 await vm.runInContext("simpanFormServer(json,new URL('https://synthetic.invalid/timbangan/api/v1/timbang-kedua/7'))",ctx);
 assert.equal(fetches.length,1);assert.equal([...data.keys()].filter(k=>k.includes('-form-')).length,1);
 await vm.runInContext("simpanFormServer(reply,new URL('https://synthetic.invalid/timbangan/tiket'))",ctx);assert.equal(fetches.length,1);
});
