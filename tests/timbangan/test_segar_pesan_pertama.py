"""Execute native refresh controller: first marker, guarded retry and races."""
import json
from pathlib import Path
import shutil
import subprocess

import pytest

JS = Path(__file__).resolve().parents[2]/'app/timbangan/static/app.js'
NODE = shutil.which('node')


@pytest.mark.parametrize('case', ['first','same','inflight','continuous','input','dirty','queue','hidden','failure','redirect','account','url'])
def test_first_marker_requires_verified_content(case):
    if NODE is None:
        pytest.skip('Node diperlukan untuk menjalankan controller JavaScript')
    source = JS.read_text()
    controller = source[source.index('    var badan = document.body;'):source.rindex('\n  })();')]
    script = r'''
const assert = require('assert'), vm = require('vm');
const source = SOURCE, scenario = CASE;
let calls=[], intervals=[], timers=[], streams=[], events={}, swaps=0;
let root={innerHTML:'old',querySelectorAll:()=>[],cloneNode(){return {innerHTML:this.innerHTML,querySelectorAll:()=>[]}}};
const body={dataset:{segarOtomatis:'1',akunId:'1'}};
const document={body,visibilityState:'visible',activeElement:null,title:'old',
  addEventListener:(name,fn)=>{(events[name]||(events[name]=[])).push(fn)},
  querySelector:s=>s==='.bingkai'?root:null};
let queued=false;
const window={timbangan:{},timbanganLuring:{adaTertunda:()=>queued},addEventListener:()=>{},dispatchEvent:()=>{}};
window.EventSource=class {constructor(){streams.push(this)}close(){}};
const readState={ambil:()=>({}),pulihkan:()=>{},tukar:(r,n)=>{swaps++;r.innerHTML=n.innerHTML}};
window.KEADAAN_BACA=readState;
const location={href:'/timbangan/laporan'};
const sandbox={window,document,location,localStorage:{getItem:()=> '[]'},
  PREFIX:'/timbangan',GUDANG:'fixture',VERSI_JALAN:'133',tawarkanVersi:()=>{},
  EventSource:window.EventSource,KEADAAN_BACA:readState,Event:class{},
  DOMParser:class {parseFromString(s){let j=JSON.parse(s);return {title:'fresh',body:{dataset:{akunId:j.account||'1'}},querySelector:()=>({innerHTML:j.content,querySelectorAll:()=>[]})}}},
  setInterval:fn=>{intervals.push(fn);return intervals.length},clearInterval:()=>{},
  setTimeout:fn=>{timers.push(fn);return timers.length},clearTimeout:()=>{},
  fetch:url=>new Promise((resolve,reject)=>calls.push({url,resolve,reject}))};
vm.runInNewContext('(function(){'+source+'})();',sandbox);
const push=n=>streams[streams.length-1].onmessage({data:JSON.stringify({n,versi:'133'})});
const tick=()=>intervals.forEach(fn=>fn());
async function flush(){for(let n=0;n<12;n++)await Promise.resolve();while(timers.length){timers.shift()();for(let n=0;n<12;n++)await Promise.resolve()}}
function answer(i,content='fresh',extra={}){calls[i].resolve({ok:true,redirected:false,text:()=>Promise.resolve(JSON.stringify({content,account:'1',...extra}))})}
(async()=>{
  if(scenario==='input')document.activeElement={tagName:'INPUT'};
  if(scenario==='queue')queued=true;
  if(scenario==='hidden')document.visibilityState='hidden';
  if(scenario==='dirty')events.input[0]({target:{form:{method:'post'}}});
  push('one');
  if(['input','queue','hidden','dirty'].includes(scenario)){
    assert.equal(calls.length,0);tick();assert.equal(calls.length,0);
    if(scenario==='dirty'){assert.equal(root.innerHTML,'old');return}
    document.activeElement=null;queued=false;document.visibilityState='visible';tick();assert.equal(calls.length,1);
  }else assert.equal(calls.length,1,'first valid marker must check SSR content');
  if(scenario==='inflight'){
    push('two');assert.equal(calls.length,1);answer(0,'obsolete');await flush();
    assert.equal(root.innerHTML,'obsolete','single-flight snapshot must make progress');assert.equal(calls.length,2);
    answer(1,'latest');await flush();assert.equal(root.innerHTML,'latest');tick();assert.equal(calls.length,2);return;
  }
  if(scenario==='continuous'){
    for(let i=0;i<4;i++){
      push('during-'+i);assert.equal(calls.length,i+1,'no overlapping GET');
      answer(i,'snapshot-'+i);await flush();
      assert.equal(root.innerHTML,'snapshot-'+i,'continuous changes must not starve UI');
      assert.equal(calls.length,i+2,'one pending read, not a fan-out');
    }
    answer(4,'latest');await flush();tick();assert.equal(root.innerHTML,'latest');assert.equal(calls.length,5);return;
  }
  if(scenario==='failure')calls[0].reject(new Error('fixture network failure'));
  else if(scenario==='redirect')calls[0].resolve({ok:true,redirected:true});
  else if(scenario==='account')answer(0,'foreign',{account:'2'});
  else if(scenario==='url'){location.href='/timbangan/';answer(0,'obsolete')}
  else answer(0,scenario==='same'?'old':'fresh');
  await flush();
  if(['failure','redirect','account','url'].includes(scenario)){
    assert.equal(root.innerHTML,'old');assert.equal(calls.length,1,'no unbounded retry');
    tick();assert.equal(calls.length,2);answer(1);await flush();
  }
  assert.equal(root.innerHTML,scenario==='same'?'old':'fresh');
  const expected= calls.length;tick();push('one');await flush();assert.equal(calls.length,expected,'verified same marker must not repeat HTML GET');
  if(scenario==='same')assert.equal(swaps,0,'unchanged content must not flicker');
})().catch(e=>{console.error(e);process.exitCode=1});
'''.replace('SOURCE', json.dumps(controller)).replace('CASE', json.dumps(case))
    done=subprocess.run([NODE,'-e',script],capture_output=True,text=True,timeout=10)
    assert done.returncode==0,done.stdout+done.stderr
