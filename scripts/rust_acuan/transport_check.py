"""Uji protokol loopback: server membalas sesudah sisi kirim klien ditutup."""
import asyncio,ast,json
from pathlib import Path
from types import SimpleNamespace
ROOT=Path(__file__).resolve().parents[2]
async def main():
 source=(ROOT/'scripts/rust_acuan/browser_client.py').read_text();tree=ast.parse(source);fn=next(n for n in next(n for n in tree.body if isinstance(n,ast.AsyncFunctionDef) and n.name=='main').body if isinstance(n,ast.AsyncFunctionDef) and n.name=='forward')
 body=b'fixture-response-'*20000
 async def backend(reader,writer):
  try:
   request=await reader.read();assert request.startswith(b'GET /uji ')
   writer.write(b'HTTP/1.1 200 OK\r\nContent-Length: '+str(len(body)).encode()+b'\r\nConnection: close\r\n\r\n'+body);await writer.drain()
  finally:writer.close();await writer.wait_closed()
 server=await asyncio.start_server(backend,'127.0.0.1',0);network={'online':True};sockets=set()
 env={'asyncio':asyncio,'network':network,'sockets':sockets,'backend':SimpleNamespace(hostname='127.0.0.1',port=server.sockets[0].getsockname()[1])}
 exec(compile(ast.fix_missing_locations(ast.Module(body=[fn],type_ignores=[])),'actual-browser-proxy','exec'),env)
 proxy=await asyncio.start_server(env['forward'],'127.0.0.1',0)
 try:
  reader,writer=await asyncio.open_connection('127.0.0.1',proxy.sockets[0].getsockname()[1]);writer.write(b'GET /uji HTTP/1.1\r\nHost: localhost\r\nConnection: close\r\n\r\n');await writer.drain();writer.write_eof()
  response=await asyncio.wait_for(reader.read(),2);writer.close();await writer.wait_closed()
  result=dict(response_bytes=len(response),expected_body_bytes=len(body),complete=response.endswith(body),production=False)
  print(json.dumps(result));assert result['complete'],'Proxy truncated a legal TCP half-close response'
  import os
  (Path(os.environ['UJI_RUST_OUT'])/'evidence/tcp-half-close.json').write_text(json.dumps(result,indent=2))
 finally:
  for w in list(sockets):w.close()
  proxy.close();server.close();await proxy.wait_closed();await server.wait_closed()
asyncio.run(main())
