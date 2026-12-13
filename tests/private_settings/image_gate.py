"""Bounded operator image gate only. Reviewed product anchor848e2e1 stays frozen.
Default is read-only preflight; execute needs an existing local Linux Docker.
No provisioning, publication, deploy, device or production credential access.
"""
from __future__ import annotations
import argparse,collections,gzip,hashlib,io,ipaddress,json,os,re,secrets,shutil,signal,socket,stat,subprocess,sys,tarfile,tempfile,threading,time
from pathlib import Path
from urllib.parse import urlsplit,quote,urlencode
from urllib.request import Request,build_opener,HTTPCookieProcessor,HTTPRedirectHandler
from urllib.error import HTTPError,URLError
from http.cookiejar import CookieJar

BASE='3ca32b8706df46309cc4c06eadd27e7793dd991a'
ANCHOR='848e2e141ade21b9b6b0ed4ea93574133aafa63b' # Label only; no private Git-object dependency.
BASE_TREE='0c6c6822301b8132820f28bb5450b72eaf5bfdb7'
PRODUCT_IDENTITIES={'app/timbangan/antrean/business/services.py': ('100644', 'e065475d9addd338196724f375be95d1883b42ae'), 'app/timbangan/antrean/persistence/dao.py': ('100644', 'c72cd7840ff28845bdc082a2a5e4d9dd84eb9a6a'), 'app/timbangan/antrean/persistence/repositories.py': ('100644', 'f39fde2d29ceac6fd47fe98b67015c558ffdf51c'), 'app/timbangan/operator/__init__.py': ('100644', 'e69de29bb2d1d6434b8b29ae775ad8c2e48c5391'), 'app/timbangan/operator/business/__init__.py': ('100644', 'e69de29bb2d1d6434b8b29ae775ad8c2e48c5391'), 'app/timbangan/operator/business/navigation.py': ('100644', 'b67dfea982deece4f30e0a522e23309d0ca45480'), 'app/timbangan/operator/business/reads.py': ('100644', '9d9e56ee6fb017801151b067b93877f1b159b1f9'), 'app/timbangan/operator/business/riwayat_model.py': ('100644', '65a5a26e30fe81b26c29512fce0e4f0826ce36c5'), 'app/timbangan/operator/persistence/__init__.py': ('100644', 'e69de29bb2d1d6434b8b29ae775ad8c2e48c5391'), 'app/timbangan/operator/persistence/riwayat.py': ('100644', '706ac931462f4b83969b3c2d3b5e78813f6a46c3'), 'app/timbangan/operator/presentation/__init__.py': ('100644', 'e69de29bb2d1d6434b8b29ae775ad8c2e48c5391'), 'app/timbangan/operator/presentation/controllers.py': ('100644', '94f254ff87e5ad3f4df476d51442f685a3bebebf'), 'app/timbangan/operator/presentation/endpoints.py': ('100644', 'efb145abc0a752976ea22b8671bd2d1f96ee21f2'), 'app/timbangan/routes/pos.py': ('100644', 'a98c59c9ce9e438d145fdd0efff83943fdaf744e'), 'app/timbangan/routes/transaksi.py': ('100644', 'c9803c855e29a7ac5f198d2d2ee712880a409a77'), 'app/timbangan/templates/tiket.html': ('100644', '797f0b795bf12dc61506cfbc079ca25ad42ddceb'), 'app/timbangan/web.py': ('100644', 'e86ecb6ef074c588308a571effd5412e3b82e85e'), 'backend/src/bootstrap/mod.rs': ('100644', '8d54b0d7652b615cb90102a0af25d9be29c41824'), 'backend/src/business/models/antrean.rs': ('100644', '835c01ce3f1222d025f679694a09607d63b39e70'), 'backend/src/business/ports/antrean.rs': ('100644', 'ebac6dc080917c98fcd355d7824bdfdfdabd028b'), 'backend/src/business/use_cases/antrean.rs': ('100644', '1df0b8bf2e8248446568858432e499666eaa445e'), 'backend/src/persistence/dao/antrean.rs': ('100644', 'cb433096f0d7793800be2483d19f51ef0bf87a08'), 'backend/src/persistence/repositories/antrean.rs': ('100644', '94d31d6f2106d47036bfba7822b442c2f291ceef'), 'backend/src/presentation/controllers/antrean.rs': ('100644', 'd214c42a4aec1469ff73363baa066aad413fa123'), 'backend/src/presentation/endpoints/antrean.rs': ('100644', '6aa5c4da60c2240fe99c36d1a210bb6fa55f5e1a'), 'contracts/openapi/operator-v1.json': ('100644', 'be8ea489c9541c7571832c471700ddfceae561ff'), 'frontend/package.json': ('100644', '6dae47e5b59bfbd2831ede8aafb904d9a977365d'), 'frontend/src/api/operator-generated.ts': ('100644', '63bc9669a7aeab486b6c07ca1a45a8bd5a9e110a'), 'frontend/src/api/riwayat.ts': ('100644', 'c0858ce00a2944937a9a58a80164fecc232c0820'), 'frontend/src/api/truk.test.ts': ('100644', 'd6f0425fda910fbd30fa795bfd024801be7d8bfd'), 'frontend/src/api/truk.ts': ('100644', '2b12ebb31c28543151581de0d8e6f5e862b3ce8d'), 'frontend/src/app/main.tsx': ('100644', 'd7a89c2e8e6ed3ccd1e45fc981f70ae9712e9a18'), 'frontend/src/components/TeraFlowShell.test.tsx': ('100644', '446b2d70e61eb5aa4cdeb43eac6356ec56a4787e'), 'frontend/src/components/TeraFlowShell.tsx': ('100644', 'b2fd63dc3d100a279d21bb654f6fe670e828fed9'), 'frontend/src/features/antrean/TrukApp.test.tsx': ('100644', 'c989fe8e11e1d0200bf03867c5a60657e687a73d'), 'frontend/src/features/antrean/TrukApp.tsx': ('100644', '30250d66495ebc77fc51dfe187cae581ecd21aa2'), 'frontend/src/features/riwayat/HistoryApp.test.tsx': ('100644', 'edd57d28c6854fcb517d9fe3974efe06ea44133f'), 'frontend/src/features/riwayat/HistoryApp.tsx': ('100644', 'aa2e504cb45259c650b74843a4496aec997c80f4'), 'frontend/src/features/riwayat/fixtures.ts': ('100644', 'a607dc7729183bfe71ccf0af3d091655a22633f6'), 'frontend/src/features/riwayat/riwayat.test.ts': ('100644', '135fc2a487d08028fe67094a204eace0b81ec64a')}
SCHEMA="0051_pengiriman_pk"
PG_IMAGE="postgres:18.6@sha256:e3d24f6906d0760bf4da0dae872415391ededefad23fd471c47dc53b0ddf3c42"
GATE_PATHS={".github/workflows/uji.yml","tests/private_settings/image_gate.py","tests/private_settings/image_fixture.py","tests/private_settings/test_image_gate.py"}
CONTEXT=["Dockerfile",".dockerignore","requirements.txt","hmu_dokumen","hmu_core","hmu_identitas","app","frontend","contracts","backend","rust-reader","migrations","scripts","docker","alembic.ini"]
PRODUCT={'app/timbangan/antrean/business/services.py': '6972c7b705a460f66dd622a3e771db2e478037016094f10be56edb76dda17b6d', 'app/timbangan/antrean/persistence/dao.py': '53885b7c6b16708b5bb674e0016f21a2506585050d811340302f5b411e8d020c', 'app/timbangan/antrean/persistence/repositories.py': '9d25e54b99784fdce94b1a2db2c83428c216a5c72fa4135991f31442f0782294', 'app/timbangan/operator/__init__.py': 'e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855', 'app/timbangan/operator/business/__init__.py': 'e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855', 'app/timbangan/operator/business/navigation.py': 'e707c8b130cb20ae19eb98d80b1ea4b2a676ca026241b9385d6941e62ee0ac6e', 'app/timbangan/operator/business/reads.py': 'c1b411ecd28d6e618553b032c71334d4c87a44dde2ca17eab91a83e641128600', 'app/timbangan/operator/business/riwayat_model.py': 'd210f12cc57db8c02e6e90d082291e21cf60fbd11a49dde99ecff278cc7aff04', 'app/timbangan/operator/persistence/__init__.py': 'e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855', 'app/timbangan/operator/persistence/riwayat.py': 'c0b4d6845290c73c07565aa38690e33330fe24d795c41b45165dfc60c5f41273', 'app/timbangan/operator/presentation/__init__.py': 'e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855', 'app/timbangan/operator/presentation/controllers.py': 'b2bca3dea8a5e3a7ef20587f0db44ff0b305b7597cc780fc995524f0bc168407', 'app/timbangan/operator/presentation/endpoints.py': '0ea5edd256228529bebbe2213748ef004a2384242f18a6b7071c90d09680c1a2', 'app/timbangan/routes/pos.py': '28631a41d122f1c0da565b627b3dec7b2fdc786f704e056f93a72f6f4a55980c', 'app/timbangan/routes/transaksi.py': '9064275f9ea27d49026f6d14beadfcd4c2d94168944096ba973cf36db337cde4', 'app/timbangan/templates/tiket.html': '1da88f711b366ab62c2ea71d1697fe761eb05bb4cd03ab9849f0e5dc6dff095d', 'app/timbangan/web.py': 'fe9aac2c2a251df3dc86a41389a4be448869c858dd5ce72c8d3c574082dd3118', 'backend/src/bootstrap/mod.rs': 'b97cda9e91aedcd63deed325f6e12e886c8b3edba1c43eac9785988e7460b344', 'backend/src/business/models/antrean.rs': 'f006cc5f648368936b21070d1ad95fa0864599ca6c994d91de95c07f16c71c2c', 'backend/src/business/ports/antrean.rs': 'a423da06cdeb683878c4a22ac8373d108c7288bf5daaf64c2cb4d8fe72169f91', 'backend/src/business/use_cases/antrean.rs': '829848b53f3e438fe7695caea5bbc930eec87d1eb8d6b0febad4b5a2f8d17fb0', 'backend/src/persistence/dao/antrean.rs': '71b93285e6a07257ad2d465e106549a2ab788f225d231de85902d24617d5f06b', 'backend/src/persistence/repositories/antrean.rs': '6ea2001b78fc86465c30722ad0f2d6d405123750e623a9b2c4da70121227eaa6', 'backend/src/presentation/controllers/antrean.rs': '3659a3c3be9191848b742d57d64ed19721769d9ee92cdadfb705431abf0ab5d1', 'backend/src/presentation/endpoints/antrean.rs': 'b10e6ebb50834baa4945211f08dc89e2e387abbfbcf6e5a8b4f3337e67c80977', 'contracts/openapi/operator-v1.json': '560dd9f94a95207027474b9552181db173d5bdd0e5d7739284290d1199b98109', 'frontend/package.json': '80295cb88b5772609c6fc3cad0611803a4d99d65c24e8b0a8e84ea7b242abd2a', 'frontend/src/api/operator-generated.ts': 'baaa65a785d085f9320b0288759107fdd7557b45a96f800f6acb403da000dc92', 'frontend/src/api/riwayat.ts': 'ec8636e325a5f255db35c6a4f673b1b1bc934d671c740d655b07d03489f05f8e', 'frontend/src/api/truk.test.ts': 'fac950bf7f383f50c6ee43dd3c051daf125b0a050a0468dfbfc47fe765592f35', 'frontend/src/api/truk.ts': '94e1f7b2a9c906a9ad3fe17cf1d61e998e2aab16c5e5dc5c262f7ae091533449', 'frontend/src/app/main.tsx': 'f80d24c7bb06d0e80d76a2a9dd8a66676dcb41333c32b34cf3c9b17817c697ee', 'frontend/src/components/TeraFlowShell.test.tsx': '5e54462a49d7b5cd5a2acd86bd649fd9aa0df842f70f28065c3648a001da47d2', 'frontend/src/components/TeraFlowShell.tsx': '0ea26130be3cd9ae46429863e27a9b74b363e15f94dd1f2c64eb4c024b7433bc', 'frontend/src/features/antrean/TrukApp.test.tsx': '90a049995f21e7c966e859ed2e59d11bf9ab9c8eada8d94743693270919bd9c3', 'frontend/src/features/antrean/TrukApp.tsx': '23e925b67f11c5e836b59f015716bf20f07f800fd885d803ab4edf43fbf84219', 'frontend/src/features/riwayat/HistoryApp.test.tsx': '35a5a5f8c192eafe5b2aa2fe16f7c4ddf185a25e204a037b0d8f0ec974f5a73c', 'frontend/src/features/riwayat/HistoryApp.tsx': '62829b42811e817b0851a07e64db627e74fe751368b09d15d3b5e3965fb9a602', 'frontend/src/features/riwayat/fixtures.ts': '0ac496110062a1ff7da19d3b583c7370a57141e326659ee98a4868b33ba5bd75', 'frontend/src/features/riwayat/riwayat.test.ts': '58d6b588f349a414a5281c3aa567afdc7e797d2704eeb9a31ee3a859b73ce508'}
ASSETS={'baseline': [{'path': 'assets/canonical-BXE2r3oj.css', 'bytes': 162887, 'sha256': '39337fb94246e88dfa455a12c840f51cd8d0c494331b823063e9187b07c539c5'}, {'path': 'assets/index-BD3klHY-.js', 'bytes': 445489, 'sha256': 'bedd41bd8da86dd54df5e5e5e0078ce8dc89ef41da18c90fa771935c3edf4a5b'}, {'path': 'assets/theme-B_ecSGai.css', 'bytes': 231940, 'sha256': '6004d2158f6bbb6a7b9713eebad53cba203f145c48a64aa701b7ae979a75333f'}, {'path': 'index.html', 'bytes': 777, 'sha256': 'cc0bcb839ca1bb56abdead35bdafa5b5fb842af4470d35568bdd5b2d4debe885'}], 'candidate': [{'path': 'assets/canonical-BXE2r3oj.css', 'bytes': 162887, 'sha256': '39337fb94246e88dfa455a12c840f51cd8d0c494331b823063e9187b07c539c5'}, {'path': 'assets/index-DHQggKvH.js', 'bytes': 486050, 'sha256': '279d73c13ab3e68136615da181150e97643e58d014f2425bff6df2bfad371be7'}, {'path': 'assets/theme-B_ecSGai.css', 'bytes': 231940, 'sha256': '6004d2158f6bbb6a7b9713eebad53cba203f145c48a64aa701b7ae979a75333f'}, {'path': 'index.html', 'bytes': 777, 'sha256': 'b86d6d5a6c7461cd8aaf77fa4479241b7240fc011a75e272c163077c78d763e1'}]}
class GateError(RuntimeError):
    def __init__(self,code,exit_code=None,diagnostic_tail=None):
        super().__init__(code);self.code=code;self.exit_code=exit_code;self.diagnostic_tail=diagnostic_tail
def require(condition,code):
    if not condition:raise GateError(code)
def sha(raw):return hashlib.sha256(raw).hexdigest()
_ORIGIN_PROOF=object()
class FixtureOrigin(str):
    def __new__(cls,value,proof):
        require(proof is _ORIGIN_PROOF,"UNVERIFIED_FIXTURE_ORIGIN")
        return super().__new__(cls,value)
def clean_origin(origin):
    u=urlsplit(origin)
    verified=isinstance(origin,FixtureOrigin)
    require(u.scheme=="http"and(u.hostname=="127.0.0.1"or verified)and u.port and not u.username and not u.password and u.path in("","/")and not u.query and not u.fragment,"NON_FIXTURE_ORIGIN")
    return origin if verified else origin.rstrip("/")
def internal_app_origin(d,owned,name,network,receipt=None):
    # Linux Docker host reaches its own internal bridge directly. No host port
    # publication or additional external/default-gateway network is needed.
    require(("container",name)in owned.resources and("network",network)in owned.resources,"UNTRACKED_RESOURCE")
    prefix=receipt["stage"]if receipt is not None else"endpoint"
    def step(suffix):
        if receipt is not None:receipt["stage"]=prefix+"_"+suffix
    step("network")
    _,raw=d.run("network","inspect",network)
    info=json.loads(raw);require(isinstance(info,list)and len(info)==1,"FIXTURE_NETWORK_SHAPE");info=info[0]
    require(info.get("Name")==network and info.get("Driver")=="bridge"and info.get("Internal")is True and info.get("Labels",{}).get("hmu.fixture.owner")==owned.owner,"FIXTURE_NETWORK_SCOPE")
    require((info.get("Options")or{}).get("com.docker.network.bridge.gateway_mode_ipv4")in(None,"nat"),"FIXTURE_BRIDGE_MODE")
    step("owner")
    _,labels=d.run("inspect",name,"--format",'{{json .Config.Labels}}')
    require(json.loads(labels).get("hmu.fixture.owner")==owned.owner,"OWNER_LABEL_MISMATCH")
    step("address")
    _,raw=d.run("inspect",name,"--format",'{{json .NetworkSettings.Networks}}')
    endpoints=json.loads(raw);require(isinstance(endpoints,dict)and set(endpoints)=={network},"FIXTURE_NETWORK_SCOPE")
    endpoint=endpoints[network]
    require(bool(info.get("Id"))and endpoint.get("NetworkID")==info["Id"],"FIXTURE_NETWORK_ID")
    try:
        address=ipaddress.IPv4Address(endpoint["IPAddress"])
        nets=[ipaddress.IPv4Network(x["Subnet"])for x in info["IPAM"]["Config"]if":"not in x["Subnet"]]
    except(KeyError,TypeError,ValueError):raise GateError("FIXTURE_ADDRESS_INVALID")
    private=[ipaddress.IPv4Network(x)for x in("10.0.0.0/8","172.16.0.0/12","192.168.0.0/16")]
    require(any(address in n for n in private)and any(address in n and address not in(n.network_address,n.broadcast_address)for n in nets),"FIXTURE_ADDRESS_SCOPE")
    return FixtureOrigin("http://"+str(address)+":8080",_ORIGIN_PROOF)
def local_endpoint(value):
    require(value.startswith("unix:///")and"\n"not in value and"\r"not in value,"REMOTE_DOCKER_REFUSED")
    return value
def source(repo,candidate):
    require(bool(re.fullmatch("[0-9a-f]{40}",candidate)),"INVALID_SHA")
    def git(*args):return subprocess.check_output(["git","-C",str(repo),*args],timeout=15)
    require(git("rev-parse",candidate).decode().strip()==candidate,"SOURCE_SHA_MISMATCH")
    require(git("rev-parse",BASE+"^{tree}").decode().strip()==BASE_TREE,"BASE_TREE_CHANGED")
    parents=git("show","-s","--format=%P",candidate).decode().split()
    require(parents==[BASE],"BASE_PARENT_CHANGED")
    # Expected identities come from the reviewed frozen manifest, never from candidate content.
    require(set(PRODUCT)==set(PRODUCT_IDENTITIES),"TRUSTED_MANIFEST_INCONSISTENT")
    changed=set(filter(None,git("diff","--no-renames","--name-only","-z",BASE,candidate).decode().split("\0")))
    require(changed==set(PRODUCT)|GATE_PATHS,"SOURCE_SCOPE_CHANGED")
    entries={}
    for raw in git("ls-tree","-r","-z","--full-tree",candidate).split(b"\0"):
        if raw:
            metadata,path=raw.split(b"\t",1);mode,kind,blob=metadata.decode().split()
            entries[path.decode()]=(mode,kind,blob)
    for path,expected in PRODUCT.items():
        require(path in entries,"PRODUCT_PATH_MISSING")
        mode,kind,blob=entries[path];fixed_mode,fixed_blob=PRODUCT_IDENTITIES[path]
        require(mode==fixed_mode and kind=="blob","PRODUCT_MODE_CHANGED")
        require(sha(git("show",candidate+":"+path))==expected,"PRODUCT_HASH_CHANGED")
        require(blob==fixed_blob,"PRODUCT_BLOB_CHANGED")
    for path in GATE_PATHS:
        require(path in entries and entries[path][:2]==("100644","blob"),"TOOLING_MODE_CHANGED")
    require(git("show",BASE+":Dockerfile")==git("show",candidate+":Dockerfile"),"DOCKERFILE_CHANGED")
    return {"base":BASE,"image_commit":candidate,"product_anchor":ANCHOR,"product_files":len(PRODUCT),"tooling_overlay":sorted(GATE_PATHS)}
def materialize(repo,ref,destination):
    data=subprocess.check_output(["git","-C",str(repo),"archive","--format=tar",ref,*CONTEXT],timeout=30)
    require(len(data)<=64*1024*1024,"CONTEXT_TOO_LARGE")
    with tarfile.open(fileobj=io.BytesIO(data))as archive:
        for item in archive:
            p=Path(item.name)
            require(not p.is_absolute()and".."not in p.parts and not any(x.startswith(".env")for x in p.parts),"UNSAFE_CONTEXT_PATH")
            require(item.isdir()or item.isfile(),"CONTEXT_LINK_OR_DEVICE")
            target=destination/p
            if item.isdir():target.mkdir(parents=True,exist_ok=True)
            else:
                target.parent.mkdir(parents=True,exist_ok=True)
                target.write_bytes(archive.extractfile(item).read());target.chmod(0o755 if item.mode&0o111 else 0o644)
class Budget:
    def __init__(self,seconds,clock=time.monotonic):
        require(300<=seconds<=2400,"BUDGET_OUT_OF_RANGE")
        self.clock=clock;self.ends=clock()+seconds
    def seconds(self,cap):
        remain=self.ends-self.clock()-90
        require(remain>0,"GATE_DEADLINE")
        return min(cap,remain)
class Redactor:
    def __init__(self):self.values=[]
    def add(self,value):
        if value:self.values.extend([value,quote(value,safe="")])
    def text(self,value):
        for secret in sorted(set(self.values),key=len,reverse=True):value=value.replace(secret,"[redacted]")
        value=re.sub(r"postgres(?:ql)?(?:\+asyncpg)?://[^@\s]+@", "postgresql://[redacted]@",value)
        return value[-16384:]
class Process:
    def __init__(self):self.last_tail="";self.resolved_from=set();self.first_failure_tail=""
    def run(self,args,timeout,input_data=None,env=None,check=True):
        p=subprocess.Popen([str(x)for x in args],stdin=subprocess.PIPE if input_data is not None else subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,env=env,start_new_session=True)
        parts=collections.deque();size=0;input_errors=[];self.resolved_from=set()
        def read():
            nonlocal size
            previous=b""
            for chunk in iter(lambda:p.stdout.read(4096),b""):
                combined=previous+chunk
                for match in re.findall(rb"docker.io/library/(?:node|rust|python):[a-zA-Z0-9._-]+@sha256:[0-9a-f]{64}",combined):self.resolved_from.add(match.decode())
                previous=combined[-512:]
                parts.append(chunk);size+=len(chunk)
                while size>262144 and len(parts)>1:size-=len(parts.popleft())
        def write():
            try:p.stdin.write(input_data);p.stdin.close()
            except (BrokenPipeError,OSError):input_errors.append(True)
        thread=threading.Thread(target=read,daemon=True);thread.start()
        writer=None
        if input_data is not None:
            writer=threading.Thread(target=write,daemon=True);writer.start()
        try:
            p.wait(timeout=timeout)
        except BaseException as exc:
            try:os.killpg(p.pid,signal.SIGTERM)
            except ProcessLookupError:pass
            try:p.wait(timeout=2)
            except subprocess.TimeoutExpired:
                os.killpg(p.pid,signal.SIGKILL);p.wait(timeout=2)
            if isinstance(exc,subprocess.TimeoutExpired):raise GateError("COMMAND_TIMEOUT")
            raise
        finally:
            thread.join(timeout=2)
            if writer:writer.join(timeout=2)
            self.last_tail=b"".join(parts).decode(errors="replace")[-65536:]
            p.stdout.close()
            if p.stdin and not p.stdin.closed:p.stdin.close()
        require(not input_errors,"COMMAND_INPUT_FAILURE")
        if check and p.returncode!=0:
            if not self.first_failure_tail:self.first_failure_tail=self.last_tail
            raise GateError("COMMAND_FAILED",exit_code=p.returncode,diagnostic_tail=self.last_tail)
        return p.returncode,self.last_tail.strip()
class Docker:
    def __init__(self,exe,endpoint,process,budget,config):
        self.exe=exe;self.endpoint=local_endpoint(endpoint);self.process=process;self.budget=budget
        self.env=os.environ.copy();self.env.pop("DOCKER_HOST",None);self.env.pop("DOCKER_CONTEXT",None);self.env["DOCKER_CONFIG"]=str(config)
    def run(self,*args,cap=120,input_data=None,check=True,cleanup=False):
        try:return self.process.run([self.exe,"--host",self.endpoint,*args],cap if cleanup else self.budget.seconds(cap),input_data,self.env,check)
        except GateError as exc:
            exc.command_kind={"run":"docker_run","port":"docker_port","inspect":"docker_inspect","exec":"docker_exec","build":"docker_build","network":"docker_network","container":"docker_container","image":"docker_image"}.get(args[0])
            if exc.diagnostic_tail is None:exc.diagnostic_tail=self.process.last_tail
            if not self.process.first_failure_tail:self.process.first_failure_tail=exc.diagnostic_tail
            raise
def daemon(exe,process,receipt=None):
    require(sys.platform=="linux","NON_LINUX_DOCKER_HOST")
    def step(name):
        if receipt is not None:receipt["stage"]="docker_"+name
    if os.environ.get("DOCKER_HOST"):local_endpoint(os.environ["DOCKER_HOST"])
    step("context")
    _,endpoint=process.run([exe,"context","inspect","--format",'{{(index .Endpoints "docker").Host}}'],15)
    local_endpoint(endpoint)
    step("version")
    _,platform=process.run([exe,"--host",endpoint,"version","--format","{{.Server.Os}}/{{.Server.Arch}}"],15)
    require(platform in("linux/amd64","linux/x86_64"),"UNSUPPORTED_DOCKER_PLATFORM")
    step("security")
    _,raw=process.run([exe,"--host",endpoint,"info","--format","{{json .SecurityOptions}}"],15)
    security=json.loads(raw)
    require(isinstance(security,list)and all(isinstance(x,str)for x in security),"DOCKER_SECURITY_SHAPE")
    require(not any("rootless"in x.lower()for x in security),"ROOTLESS_DOCKER_REFUSED")
    return endpoint
def absent_resource(code,output):
    return code!=0 and bool(re.search(r"no such (?:object|image|container|network)|network [^\n]+ not found",output,re.I))
class Owned:
    def __init__(self,docker,owner,out,clock=time.monotonic):
        require(bool(re.fullmatch("[0-9a-f]{12}",owner)),"INVALID_OWNER")
        self.docker=docker;self.owner=owner;self.out=out;self.resources=[];self.clock=clock;self.cleanup_until=None
    def add(self,kind,name):
        require(kind in("container","image","network")and bool(re.fullmatch("tf-settings-"+self.owner+"-[a-z0-9-]+",name)),"UNOWNED_NAME")
        self.resources.append((kind,name))
        (self.out/"owned.json").write_text(json.dumps({"owner":self.owner,"resources":self.resources})+"\n")
        return name
    def command(self,*args,cap=10,**kw):
        if self.cleanup_until is not None:
            remain=self.cleanup_until-self.clock()
            require(remain>0,"CLEANUP_DEADLINE")
            cap=min(cap,remain)
        return self.docker.run(*args,cap=cap,cleanup=True,**kw)
    def remove(self,kind,name):
        require((kind,name)in self.resources,"UNTRACKED_RESOURCE")
        fmt='{{index .Config.Labels "hmu.fixture.owner"}}'if kind!="network"else'{{index .Labels "hmu.fixture.owner"}}'
        code,label=self.command(kind,"inspect",name,"--format",fmt,check=False,cap=10)
        if code:
            require(absent_resource(code,label),"RESOURCE_INSPECT_FAILED");return
        require(label==self.owner,"OWNER_LABEL_MISMATCH")
        action=("rm","--force")if kind=="container"else("rm",)
        self.command(kind,*action,name,cap=20)
        code,detail=self.command(kind,"inspect",name,check=False,cap=10)
        require(absent_resource(code,detail),"RESOURCE_STILL_PRESENT_OR_INSPECT_FAILED")
    def cleanup(self):
        self.cleanup_until=self.clock()+90
        failed=[]
        for kind,name in reversed(self.resources):
            try:self.remove(kind,name)
            except Exception:failed.append({"kind":kind,"name":name})
        return {"all_owned_absent":not failed,"failed":failed,"global_prune_used":False}
def same_snapshot(previous,current,logins):
    require(previous["company"]==current["company"],"FIXTURE_COMPANY_CHANGED")
    require(previous["tables"]==current["tables"]and previous["schema"]==current["schema"],"FIXTURE_DATA_OR_SCHEMA_DRIFT")
    require(previous["canary_kg"]==current["canary_kg"]=="800.125","FIXTURE_MASS_DRIFT")
    a=previous["login_records"];b=current["login_records"]
    require(len(b)==len(a)+logins and b[:len(a)]==a,"UNEXPECTED_AUTH_AUDIT_DRIFT")
def matches_assets(actual,expected):
    require(actual==expected,"IMAGE_ASSET_MISMATCH")
class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None
class Client:
    def __init__(self,origin,redactor):
        self.origin=clean_origin(origin);self.jar=CookieJar();self.redactor=redactor
        self.opener=build_opener(HTTPCookieProcessor(self.jar),NoRedirect)
    def request(self,path,data=None,cookie=None):
        require(path.startswith("/")and not path.startswith("//"),"BAD_LOCAL_PATH")
        req=Request(self.origin+path,data=urlencode(data).encode()if data else None)
        if cookie:req.add_header("Cookie",cookie)
        try:r=self.opener.open(req,timeout=5)
        except HTTPError as e:r=e
        with r:
            raw=r.read(1048577);require(len(raw)<=1048576,"HTTP_BODY_LIMIT")
            return r.code,dict(r.headers),raw
    def login(self,password):
        status,_,_=self.request("/timbangan/masuk")
        require(status==200,"LOGIN_PAGE_FAILED")
        status,headers,_=self.request("/timbangan/masuk",dict(username="fixture-operator",sandi=password,tujuan="/timbangan/pengaturan"))
        require(status==303 and header(headers,"Location")=="/timbangan/pengaturan","REAL_LOGIN_FAILED")
        for c in self.jar:self.redactor.add(c.value)
        require(any(c.name=="timbangan_sesi"for c in self.jar),"LOGIN_COOKIE_MISSING")
    def cookie(self):return "; ".join(c.name+"="+c.value for c in self.jar)
def header(headers,name):
    return next((v for k,v in headers.items()if k.lower()==name.lower()),None)
def probe_operator(client,kind,feature,company,other=None):
    paths=("/timbangan/tiket?tab=truk","/timbangan/transaksi")
    apis=("/timbangan/api/v1/antrean/truk","/timbangan/api/v1/riwayat")
    react=kind=="candidate"and feature=="1"
    for path in paths:
        status,headers,html=client.request(path)
        require(status==200 and(header(headers,"X-TeraFlow-Frontend")=="react-operator-v1")==react,"FEATURE_SELECTION")
        if react:require(b"antrean-assets/assets/"in html,"REACT_HTML_ASSETS")
        status,headers,_=client.request(path+"&mode=native"if"?"in path else path+"?mode=native")
        require(status==200 and header(headers,"X-TeraFlow-Frontend")is None,"EXPLICIT_NATIVE_FALLBACK")
    for api in apis:
        status,headers,raw=client.request(api)
        if kind=="baseline":
            require(status==404,"ROLLBACK_API_NOT_ABSENT");continue
        require(status==200,"OPERATOR_AUTH_READ")
        payload=json.loads(raw)
        require(payload["nama"]==f"Operator Sintetis {company}"and payload["akun"]=="1"and not any(k in raw.decode()for k in("password_hash","token_version")),"OPERATOR_COMPANY_SHAPE")
        reader="X-TeraFlow-Antrean-Reader"if api==apis[0]else"X-TeraFlow-Riwayat-Reader"
        require(header(headers,reader)=="laravel-rust","OPERATOR_RUST_READER")
        rows=payload["baris"]if api==apis[0]else payload["rows"]
        require(bool(rows)and all(r["kode"].startswith(f"FIXTURE-C{company}-")for r in rows),"OPERATOR_TENANT_ROWS")
        if other:
            status,_,_=Client(client.origin,client.redactor).request(api,cookie=other)
            require(status==401,"FOREIGN_COMPANY_ACCEPTED")
    if kind=="candidate":
        status,headers,raw=client.request(apis[0]+"?q=FIXTURE&kegiatan=MASUK&batas=20")
        require(status==200 and header(headers,"X-TeraFlow-Antrean-Reader")=="native"and json.loads(raw)["total"]==1,"TRUCK_FILTER_NATIVE_FALLBACK")

def browser_smoke(origin,password,redactor):
    # One image-bound browser landing for each changed route; reuse responsive QA.
    from playwright.sync_api import sync_playwright
    origin=clean_origin(origin);writes=[];errors=[]
    with sync_playwright()as pw:
        browser=pw.webkit.launch()
        try:
            ctx=browser.new_context(viewport={"width":390,"height":844},service_workers="block")
            page=ctx.new_page();page.on("pageerror",lambda e:errors.append(str(e)))
            page.on("request",lambda r:writes.append(urlsplit(r.url).path)if r.method not in("GET","HEAD","OPTIONS")else None)
            page.goto(origin+"/timbangan/masuk?next=%2Ftimbangan%2Fpengaturan",wait_until="load",timeout=20000)
            page.locator('[name="username"]').fill("fixture-operator");page.locator('[name="sandi"]').fill(password)
            page.get_by_role("button",name="Masuk",exact=True).click(timeout=15000)
            page.wait_for_url(origin+"/timbangan/pengaturan",timeout=15000)
            for path,selector in(("/timbangan/tiket?tab=truk","a.tf-ticket"),("/timbangan/transaksi","tr.rh-item")):
                page.goto(origin+path,wait_until="load",timeout=20000)
                page.locator(selector).first.wait_for(state="visible",timeout=15000)
                require(page.locator("#menu-timbang").count()==1,"BROWSER_OPERATOR_SHELL")
                require(not page.evaluate("document.documentElement.scrollWidth>innerWidth"),"BROWSER_OVERFLOW")
            require(not errors,"BROWSER_PAGE_ERROR")
            require(writes.count("/timbangan/masuk")==1 and set(writes)<={"/timbangan/masuk","/timbangan/monitoring/aktivitas"},"UNEXPECTED_BROWSER_WRITE")
            for c in ctx.cookies():redactor.add(c["value"])
            return {"engine":"webkit","viewport":390,"real_login":True,"operator_routes":2,"page_errors":0,"other_ui_suites_repeated":False}
        finally:browser.close()
def json_from_tail(text):
    try:return json.loads(text.splitlines()[-1])
    except (IndexError,ValueError):raise GateError("HELPER_OUTPUT_NOT_JSON")
def private_file(path,content):
    path.write_text(content);path.chmod(0o600)
def failure_summary(exc,stage):
    # Public receipt gets controlled metadata only, never stderr, SQL or environment.
    require(bool(re.fullmatch("[a-z0-9_]{1,64}",stage)),"UNSAFE_FAILURE_STAGE")
    tail=getattr(exc,"diagnostic_tail",None)or""
    classes=sorted(set(re.findall(r"(?m)^(?:[a-zA-Z_][a-zA-Z0-9_]*\.)*([A-Z][A-Za-z0-9_]*(?:Error|Exception))(?::|$)",tail)))[:8]
    exit_code=getattr(exc,"exit_code",None)
    if not isinstance(exit_code,int)or not -255<=exit_code<=255:exit_code=None
    summary={"stage":stage,"code":exc.code if isinstance(exc,GateError)else type(exc).__name__,"exit_code":exit_code,"exception_classes":classes}
    command_kind=getattr(exc,"command_kind",None)
    if command_kind in{"docker_run","docker_port","docker_inspect","docker_exec","docker_build","docker_network","docker_container","docker_image"}:summary["command_kind"]=command_kind
    categories=(
        ("storage_full",r"no space left on device"),
        ("memory_allocation_failed",r"out of memory|cannot allocate memory"),
        ("registry_rate_limit",r"toomanyrequests|pull rate limit"),
        ("registry_manifest_missing",r"manifest unknown|manifest[^\n]*not found"),
        ("container_not_running",r"container[^\n]*is not running"),
        ("dns_resolution_failed",r"temporary failure in name resolution|could not resolve host"),
        ("connection_refused",r"connection refused"),
        ("database_authentication_failed",r"password authentication failed"),
        ("database_constraint_failed",r"violates[^\n]*constraint"),
        ("permission_denied",r"permission denied|operation not permitted"),
    )
    for category,pattern in categories:
        if re.search(pattern,tail,re.I):
            summary["reason_category"]=category;break
    frames=[]
    for filename,line,function in re.findall(r'File "([^"\r\n]+)", line ([0-9]{1,7}), in ([A-Za-z_][A-Za-z0-9_]{0,63})',tail):
        if filename=="<stdin>":path="<fixture-stdin>"
        elif filename.startswith(("/app/app/","/app/scripts/"))and filename.endswith(".py")and".."not in Path(filename).parts:path=filename[5:][:160]
        else:continue
        frames.append({"path":path,"line":int(line),"function":function})
    if frames:summary["source_frames"]=frames[-4:]
    summary["first_command_stderr"]=first_stderr_safe(tail)if stage.startswith(("postgres","database_"))else {"classification":"WITHHELD_NON_POSTGRES","message":"Non-PostgreSQL command output withheld.","raw_output_included":False}
    return summary

def wait_for_postgres(d,db):
    # The official image bootstrap server accepts Unix sockets before final
    # startup. TCP remains unavailable there; wait for the final server.
    for _ in range(60):
        code,_=d.run("exec",db,"pg_isready","-h","127.0.0.1","-U","fixture","-d","fixture_admin",check=False,cap=5)
        if not code:return
        time.sleep(.5)
    raise GateError("POSTGRES_START_TIMEOUT")

PG_AUTH_QUERY="SELECT current_user,current_database(),current_setting('server_version_num'),current_setting('transaction_read_only')"
def pg_authenticated(d,db,args,cap=5,read_only=True):
    # Password stays inside the owned container, never in command arguments.
    options="-c statement_timeout=2000"+(" -c default_transaction_read_only=on"if read_only else "")
    return d.run("exec","--env","PGCONNECT_TIMEOUT=2","--env","PGOPTIONS="+options,db,
        "sh","-c",'PGPASSWORD="$POSTGRES_PASSWORD" exec "$@"',"owned-pg-auth",*args,cap=cap)
def postgres_authenticated_barrier(d,db):
    _,raw=pg_authenticated(d,db,["psql","-X","-w","-h","127.0.0.1","-p","5432","-U","fixture","-d","fixture_admin","-Atq","-F","|","-v","ON_ERROR_STOP=1","-c",PG_AUTH_QUERY])
    require(len(raw.encode())<=128,"POSTGRES_PROBE_RESPONSE_SIZE")
    require(raw.strip()=="fixture|fixture_admin|180006|on","POSTGRES_PROBE_IDENTITY_VERSION_READONLY")
    return {"tcp_final_ready":True,"authenticated_sql":True,"version_num":180006,"readonly":True,"identity_checked":True}
def create_fixture_database(d,db,name):
    require(bool(re.fullmatch(r"tf_settings_[0-9a-f]{12}_c[12]",name)),"INVALID_FIXTURE_DATABASE_NAME")
    return pg_authenticated(d,db,["createdb","-w","-h","127.0.0.1","-p","5432","-U","fixture","--maintenance-db=fixture_admin",name],cap=10,read_only=False)
def first_stderr_safe(tail):
    # Whitelisted classification and fixed message only; no host/SQL/identifiers.
    patterns=(
        ("PG_AUTH_FAILED",r"password authentication failed|no password supplied","PostgreSQL authentication failed."),
        ("PG_TEMPLATE_BUSY",r"source database[^\n]*is being accessed|template[^\n]*is being accessed","The template database was in use."),
        ("PG_BOOTSTRAP_TRANSITION",r"database system is (?:starting up|shutting down)|server closed the connection unexpectedly|terminating connection due to administrator command","PostgreSQL reported a startup or shutdown transition."),
        ("PG_SOCKET_MISSING",r"No such file or directory[^\n]*|could not connect to server[^\n]*","The PostgreSQL client reported an unavailable local endpoint."),
        ("PG_CONNECTION_REFUSED",r"connection refused","The PostgreSQL endpoint refused the connection."),
        ("PG_DATABASE_EXISTS",r"database[^\n]*already exists","The requested database already existed."),
        ("PG_ROLE_MISSING",r"role[^\n]*does not exist","The expected PostgreSQL role was unavailable."),
        ("PG_PERMISSION_DENIED",r"permission denied|must be superuser","PostgreSQL denied the fixture operation."),
        ("PG_STORAGE_FULL",r"no space left on device","The fixture storage was full."),
    )
    for code,pattern,message in patterns:
        if re.search(pattern,tail,re.I):return {"classification":code,"message":message,"raw_output_included":False}
    return {"classification":"UNCLASSIFIED"if tail else"NOT_AVAILABLE","message":"First command failed; raw output withheld."if tail else"No first-command stderr was available.","raw_output_included":False}
def record_first_failure(out,receipt,exc):
    if "failure_detail"not in receipt:
        receipt["failure_detail"]=failure_summary(exc,receipt.get("stage","setup"))
    receipt["status"]="FAILED"
    receipt.setdefault("failure_code",receipt["failure_detail"]["code"])
    write_receipt(out,receipt) # Durable before cleanup can fail or remove PG.

def execute(repo,candidate,out,budget,receipt,process,redactor,exe,endpoint):
    owner=secrets.token_hex(6)
    with tempfile.TemporaryDirectory(prefix="private-",dir=out)as tmp:
        private=Path(tmp);private.chmod(0o700);config=private/"docker-config";config.mkdir();private_file(config/"config.json",'{"auths":{}}')
        d=Docker(exe,endpoint,process,budget,config);owned=Owned(d,owner,out);helper=Path(__file__).with_name("image_fixture.py").read_bytes()
        pw=secrets.token_hex(20);session=secrets.token_hex(32);login_password=secrets.token_hex(16)
        for value in(pw,session,login_password):redactor.add(value)
        network=owned.add("network",f"tf-settings-{owner}-net")
        db=owned.add("container",f"tf-settings-{owner}-pg")
        images={}
        try:
            receipt["stage"]="network_create"
            d.run("network","create","--internal","--label","hmu.fixture.owner="+owner,network)
            pg_env=private/"pg.env";private_file(pg_env,"POSTGRES_USER=fixture\nPOSTGRES_PASSWORD="+pw+"\nPOSTGRES_DB=fixture_admin\n")
            receipt["stage"]="postgres_start"
            d.run("run","--detach","--name",db,"--label","hmu.fixture.owner="+owner,"--network",network,"--network-alias","fixture-pg","--memory","256m","--memory-swap","256m","--cpus","1","--tmpfs","/var/lib/postgresql:rw,noexec,nosuid,size=536870912","--env-file",str(pg_env),PG_IMAGE,"postgres","-c","shared_buffers=16MB","-c","max_connections=12","-c","jit=off")
            receipt["stage"]="postgres_ready"
            wait_for_postgres(d,db)
            receipt["stage"]="postgres_authenticated_sql"
            receipt["postgres_barrier"]=postgres_authenticated_barrier(d,db)
            envs={}
            for company in(1,2):
                name=f"tf_settings_{owner}_c{company}"
                receipt["stage"]=f"database_c{company}_create"
                create_fixture_database(d,db,name)
                fields={"DATABASE_URL":f"postgresql+asyncpg://fixture:{pw}@fixture-pg:5432/{name}","HMU_COMPANY_ID":str(company),"HMU_RUANG_DATA":f"00000000-0000-0000-0000-{company:012d}","HMU_SESI_LAMA_SAMPAI":"0","TF_GATE_OWNER":owner,"TF_GATE_LOGIN_PASSWORD":login_password,"TIMBANGAN_SECRET_KEY":session,"SECRET_KEY":session,"TIMBANGAN_ADMIN_PASSWORD":"","PRODUKSI_API_URL":"","PRODUKSI_WEB_URL":"","PRODUKSI_API_TOKEN":"","INTERNAL_API_TOKEN":"","CONSOLE_WEBSITE_URL":"","KLEDO_API_KEY":"","APP_TIMEZONE":"Asia/Jakarta","PORT":"8080","HTTP_PROXY":"","HTTPS_PROXY":"","http_proxy":"","https_proxy":""}
                env=private/f"company-{company}.env";private_file(env,"\n".join(k+"="+v for k,v in fields.items())+"\n");envs[company]=env
            for kind,ref in(("baseline",BASE),("candidate",candidate)):
                receipt["stage"]="build_"+kind
                context=private/kind;context.mkdir();materialize(repo,ref,context)
                tag=owned.add("image",f"tf-settings-{owner}-{kind}");images[kind]=tag
                d.run("build","--progress","plain","--platform","linux/amd64","--label","hmu.fixture.owner="+owner,"--label","org.opencontainers.image.revision="+ref,"--build-arg","RAILWAY_GIT_COMMIT_SHA="+ref,"--tag",tag,str(context),cap=900)
                bases=sorted(process.resolved_from)
                require(all(any("/"+language+":"in b for b in bases)for language in("node","rust","python")),"RESOLVED_BASE_DIGEST_MISSING")
                _,image_id=d.run("image","inspect",tag,"--format","{{.Id}}")
                require(bool(re.fullmatch("sha256:[0-9a-f]{64}",image_id)),"IMAGE_ID_INVALID")
                receipt["images"][kind]={"id":image_id,"commit":ref,"kind":"source_rebuild_not_historic_Railway_image","resolved_base_images":bases}
            receipt["image_build_pass"]=True
            for company in(1,2):
                env=envs[company]
                seed_name=owned.add("container",f"tf-settings-{owner}-seed-c{company}")
                receipt["stage"]=f"database_c{company}_seed"
                try:d.run("run","--rm","--name",seed_name,"--label","hmu.fixture.owner="+owner,"--interactive","--memory","256m","--memory-swap","256m","--cpus","1","--network",network,"--env-file",str(env),"--entrypoint","python",images["baseline"],"-","seed",input_data=helper,cap=90)
                except (Exception,KeyboardInterrupt)as exc:
                    if "failure_detail"not in receipt:receipt["failure_detail"]=failure_summary(exc,receipt["stage"])
                    raise
                finally:owned.remove("container",seed_name)
            cookies={};snapshots={}
            def helper_call(container,action):
                _,tail=d.run("exec","--interactive",container,"python","-",action,input_data=helper,cap=25)
                return json_from_tail(tail)
            def cycle(company,kind,feature,other=None,smoke=False):
                stage="warm"if kind=="baseline"and company not in snapshots else"rollback"if kind=="baseline"else"default"if feature is None else"on"if feature=="1"else"off"
                name=owned.add("container",f"tf-settings-{owner}-c{company}-{stage}")
                args=["run","--detach","--name",name,"--label","hmu.fixture.owner="+owner,"--network",network,"--memory","1024m","--memory-swap","1024m","--cpus","2","--env-file",str(envs[company])]
                if feature is not None:args+=["--env","TERAFLOW_REACT_OPERATOR="+feature]
                receipt["stage"]=f"c{company}_{stage}_container_start"
                d.run(*args,images[kind]) # Actual production ENTRYPOINT and CMD.
                try:
                    receipt["stage"]=f"c{company}_{stage}_endpoint"
                    origin=internal_app_origin(d,owned,name,network,receipt);client=Client(origin,redactor)
                    receipt["stage"]=f"c{company}_{stage}_health"
                    deadline=time.monotonic()+min(45,budget.seconds(45));healthy=None
                    while time.monotonic()<deadline:
                        try:
                            status,_,raw=client.request("/health");healthy=json.loads(raw)
                            if status==200 and healthy.get("status")=="ok":break
                        except (URLError,ValueError,ConnectionError,OSError):pass
                        time.sleep(.25)
                    else:raise GateError("APP_START_TIMEOUT")
                    ref=BASE if kind=="baseline"else candidate
                    require(healthy["build"]["commit"]==ref and healthy["company_id"]==company and healthy["skema"]["revisi"]==SCHEMA and healthy["skema"]["selaras"],"IMAGE_HEALTH_IDENTITY")
                    receipt["stage"]=f"c{company}_{stage}_assets"
                    actual=helper_call(name,"assets");matches_assets(actual,ASSETS[kind])
                    for a in actual:
                        if a["path"]=="index.html":continue
                        status,_,raw=client.request("/timbangan/antrean-assets/"+a["path"])
                        require(status==200 and sha(raw)==a["sha256"],"SERVED_ASSET_MISMATCH")
                    receipt["stage"]=f"c{company}_{stage}_http"
                    for api in("/timbangan/api/v1/antrean/truk","/timbangan/api/v1/riwayat"):
                        status,_,_=client.request(api);require(status==(404 if kind=="baseline"else 401),"ANONYMOUS_GATE")
                    client.login(login_password)
                    probe_operator(client,kind,feature,company,other)
                    row={"company":company,"stage":stage,"commit":ref,"feature":feature,"health":True,"assets":True,"real_http_login":True,"operator_read_smoke":True}
                    count=1
                    receipt["stage"]=f"c{company}_{stage}_browser"if smoke else f"c{company}_{stage}_snapshot"
                    if smoke:row["browser"]=browser_smoke(origin,login_password,redactor);count+=1
                    receipt["stage"]=f"c{company}_{stage}_snapshot"
                    after=helper_call(name,"snapshot")
                    if company in snapshots:same_snapshot(snapshots[company],after,count)
                    else:
                        require(len(after["login_records"])==count and after["canary_kg"]=="800.125","WARM_FIXTURE_TRACE")
                    snapshots[company]=after
                    row["data_schema_roles_mass_unchanged"]=stage!="warm";row["baseline_established"]=stage=="warm";row["expected_login_audit_added"]=count
                    receipt["cycles"].append(row)
                    return client.cookie()
                except (Exception,KeyboardInterrupt)as exc:
                    if "failure_detail"not in receipt:receipt["failure_detail"]=failure_summary(exc,receipt["stage"])
                    raise
                finally:owned.remove("container",name)
            for company in(1,2):cookies[company]=cycle(company,"baseline",None)
            for company in(1,2):
                cycle(company,"candidate",None,cookies[3-company])
                cycle(company,"candidate","1",cookies[3-company],smoke=company==1)
                cycle(company,"candidate","0",cookies[3-company])
                cycle(company,"baseline",None)
            receipt.update(image_startup_pass=True,image_rollback_pass=True,smoke_pass=True,status="PASS",stage="complete")
        except (Exception,KeyboardInterrupt)as exc:
            record_first_failure(out,receipt,exc)
            raise
        finally:
            receipt["cleanup"]=owned.cleanup()
            require(receipt["cleanup"]["all_owned_absent"],"OWNED_CLEANUP_FAILED")
def write_receipt(out,receipt):
    raw=json.dumps(receipt,indent=2)+"\n";require(len(raw.encode())<=131072,"RECEIPT_TOO_LARGE")
    temporary=out/"receipt.json.tmp"
    with temporary.open("w")as handle:
        handle.write(raw);handle.flush();os.fsync(handle.fileno())
    temporary.chmod(0o600);os.replace(temporary,out/"receipt.json")
def cleanup_only(out):
    # Hosted-runner finalizer after cancellation; no broad docker prune.
    ledger=out/"owned.json"
    if not ledger.exists():return {"no_resources_recorded":True,"all_owned_absent":True}
    data=json.loads(ledger.read_text())
    process=Process();exe=shutil.which("docker");require(exe is not None,"CLEANUP_NO_DOCKER")
    endpoint=daemon(exe,process)
    with tempfile.TemporaryDirectory(prefix="settings-cleanup-")as tmp:
        config=Path(tmp);private_file(config/"config.json",'{"auths":{}}')
        owned=Owned(Docker(exe,endpoint,process,Budget(300),config),data["owner"],out)
        for kind,name in data["resources"]:
            require((kind,name)not in owned.resources,"DUPLICATE_RESOURCE")
            # Validate ledger before mutating anything.
            require(kind in("container","image","network")and bool(re.fullmatch("tf-settings-"+owned.owner+"-[a-z0-9-]+",name)),"UNOWNED_NAME")
            owned.resources.append((kind,name))
        answer=owned.cleanup()
    (out/"cleanup-receipt.json").write_text(json.dumps(answer,indent=2)+"\n")
    require(answer["all_owned_absent"],"OWNED_CLEANUP_FAILED")
    return answer
ARTIFACT_PER_FILE=131072
ARTIFACT_AGGREGATE=262144 # ZIP framing still comfortably below1MiB.
ARTIFACT_KEYS={
    "receipt.json":{"status","base","candidate","product_anchor","gate_code_sha256","fixture_code_sha256","image_build_pass","image_startup_pass","image_rollback_pass","smoke_pass","images","cycles","cleanup","full_ci","publish_or_deploy","production","migration_chain_proven","fixture_postgres","reused_ui_cases","reused_postgres_cases","source","failure_code","stage","failure_detail","postgres_barrier"},
    "cleanup-receipt.json":{"no_resources_recorded","all_owned_absent","failed","global_prune_used"},
}
def prepare_artifacts(out):
    require(out.is_dir()and not out.is_symlink(),"ARTIFACT_OUTPUT_INVALID")
    stage=out/"artifacts"
    require(not stage.exists()and not stage.is_symlink(),"ARTIFACT_STAGE_EXISTS")
    require((out/"receipt.json").exists(),"ARTIFACT_RECEIPT_MISSING")
    files={};total=0
    for name,allowed in ARTIFACT_KEYS.items():
        p=out/name
        require(not p.is_symlink(),"ARTIFACT_LINK_REFUSED")
        if not p.exists():continue
        require(p.is_file()and p.stat().st_size<=ARTIFACT_PER_FILE,"ARTIFACT_FILE_LIMIT")
        raw=p.read_bytes();total+=len(raw)
        require(len(raw)<=ARTIFACT_PER_FILE and total<=ARTIFACT_AGGREGATE,"ARTIFACT_AGGREGATE_LIMIT")
        try:data=json.loads(raw)
        except ValueError:raise GateError("ARTIFACT_INVALID_JSON")
        require(isinstance(data,dict)and set(data)<=allowed,"ARTIFACT_UNKNOWN_FIELDS")
        require(not re.search(rb"postgres(?:ql)?(?:\+asyncpg)?://|BEGIN [A-Z ]*PRIVATE KEY|ghp_|github_pat_",raw),"ARTIFACT_SENSITIVE_VALUE")
        files[name]=raw
    stage.mkdir(mode=0o700)
    for name,raw in files.items():private_file(stage/name,raw.decode())
    return {"files":sorted(files),"uncompressed_bytes":total,"limit_bytes":ARTIFACT_AGGREGATE,"retention_days":1}

def interrupted(signum,frame):raise GateError("INTERRUPTED")
def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--repo",type=Path,required=True);p.add_argument("--candidate");p.add_argument("--out",type=Path,required=True);p.add_argument("--execute",action="store_true");p.add_argument("--budget",type=int,default=2400);p.add_argument("--cleanup-only",action="store_true");p.add_argument("--prepare-artifacts",action="store_true")
    a=p.parse_args(argv);signal.signal(signal.SIGTERM,interrupted)
    require(sum((a.execute,a.cleanup_only,a.prepare_artifacts))<=1,"CONFLICTING_MODES")
    if a.prepare_artifacts:
        print(json.dumps(prepare_artifacts(a.out)));return 0
    if a.cleanup_only:
        print(json.dumps(cleanup_only(a.out)));return 0
    if a.candidate is None:a.candidate=subprocess.check_output(["git","-C",str(a.repo),"rev-parse","HEAD"],timeout=15).decode().strip()
    require(not a.out.exists(),"OUTPUT_ALREADY_EXISTS");a.out.mkdir(parents=True,mode=0o700)
    receipt={"status":"NOT_RUN","base":BASE,"candidate":a.candidate,"product_anchor":ANCHOR,"gate_code_sha256":sha(Path(__file__).read_bytes()),"fixture_code_sha256":sha(Path(__file__).with_name("image_fixture.py").read_bytes()),"image_build_pass":False,"image_startup_pass":False,"image_rollback_pass":False,"smoke_pass":False,"images":{},"cycles":[],"cleanup":{"not_created":True},"full_ci":False,"publish_or_deploy":False,"production":False,"migration_chain_proven":False,"fixture_postgres":"18.6 digest-pinned; prior catalogue proof used17.12","reused_ui_cases":"source-specific receipts outside image gate","reused_postgres_cases":"source-specific receipts outside image gate"}
    process=Process();redactor=Redactor();exitcode=3
    try:
        receipt["stage"]="source_validation"
        receipt["source"]=source(a.repo,a.candidate);budget=Budget(a.budget)
        exe=shutil.which("docker")
        if not exe:receipt["status"]="BLOCKED_NO_DOCKER"
        elif not a.execute:receipt["status"]="PREFLIGHT_ONLY_NO_IMAGES"
        else:
            receipt["stage"]="docker_preflight"
            endpoint=daemon(exe,process)
            execute(a.repo,a.candidate,a.out,budget,receipt,process,redactor,exe,endpoint)
            require(receipt["status"]=="PASS","EXECUTION_INCOMPLETE");exitcode=0
    except (Exception,KeyboardInterrupt)as exc:
        receipt["status"]="FAILED";receipt.setdefault("failure_code",exc.code if isinstance(exc,GateError)else type(exc).__name__)
        if "failure_detail"not in receipt:receipt["failure_detail"]=failure_summary(exc,receipt.get("stage","setup"))
        (a.out/"diagnostic-tail.log").write_text(redactor.text(process.first_failure_tail or getattr(exc,"diagnostic_tail",None)or process.last_tail))
        exitcode=1
    finally:write_receipt(a.out,receipt)
    print(json.dumps({k:receipt[k]for k in["status","candidate","image_build_pass","image_startup_pass","image_rollback_pass","production"]}))
    return exitcode
if __name__=="__main__":raise SystemExit(main())
