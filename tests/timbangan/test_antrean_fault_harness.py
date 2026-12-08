"""Exercise fixture failure isolation and release; no database or browser."""
import asyncio,json
from starlette.requests import Request
from scripts.rust_antrean.browser_faults import Faults,API,QUERY

def request(path,query=''):
 return Request({'type':'http','method':'GET','path':path,'query_string':query.encode(),'headers':[],'server':('127.0.0.1',80),'scheme':'http'})

async def test_failure_targets_search_once_not_a_concurrent_batch():
 f=Faults();assert (await f.handle(request('/__fixture/fail-next'))).status_code==204
 assert await f.handle(request(API,'halaman=2')) is None
 assert await f.handle(request(API,'q='+QUERY+'&halaman=2')) is None
 assert f.fail_left==1
 assert (await f.handle(request(API,'q='+QUERY+'&halaman=1'))).status_code==503
 assert await f.handle(request(API,'q='+QUERY+'&halaman=1')) is None
 assert f.fail_left==0 and len(f.failures)==1

async def test_real_request_waits_for_release_but_other_page_does_not():
 f=Faults();await f.handle(request('/__fixture/hold','halaman=2'))
 t=asyncio.create_task(f.handle(request(API,'halaman=2')));await asyncio.sleep(0)
 assert not t.done() and f.arrivals==1
 assert await f.handle(request(API,'halaman=1')) is None
 await f.handle(request('/__fixture/release'));assert await t is None
 assert not f.summary()['active_hold']

async def test_hold_timeout_returns_failure_instead_of_fake_data():
 f=Faults(hold_timeout=.01);await f.handle(request('/__fixture/hold','halaman=1'))
 r=await f.handle(request(API,'halaman=1'));assert r.status_code==503
 assert json.loads(r.body)['message']=='Fixture hold timed out'
 assert not f.summary()['active_hold']
