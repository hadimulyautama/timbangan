"""Bounded Outgoing Retur first-weigh image gate. Product 1b7187c stays frozen.
Default is read-only preflight; execute needs an existing local Linux Docker.
No provisioning, publication, deploy, device or production credential access.
"""
from __future__ import annotations
import contextlib,http.client,http.server
import argparse,collections,gzip,hashlib,io,ipaddress,json,os,re,secrets,shutil,signal,socket,stat,subprocess,sys,tarfile,tempfile,threading,time
from pathlib import Path
from urllib.parse import urlsplit,quote,urlencode
from urllib.request import Request,build_opener,HTTPCookieProcessor,HTTPRedirectHandler
from urllib.error import HTTPError,URLError
from http.cookiejar import CookieJar

BASE='8e05dec9c472533f562b6415f540d86403305c65'
ANCHOR='1b7187cdb840084a0851b334d57119d24cf639de'
BASE_TREE='7febac0e41f85838c7ee44df4dfd0f55b062d5e5'
PRODUCT_IDENTITIES={'app/timbangan/retur_masuk/business/use_cases.py': ('100644', '87a0ac136ddf03bdf486a5d25b7a2d26a671e7b9'), 'app/timbangan/retur_masuk/persistence/dao.py': ('100644', 'ba0ea9cc50bbc3abc4a9d7b2c5db51de320353a1'), 'app/timbangan/retur_masuk/persistence/rust_reader.py': ('100644', 'a5ef3ebbbd67c32b83a5ea711b4ef2940dfbb4e4'), 'app/timbangan/retur_masuk/presentation/controllers.py': ('100644', 'aa403919d9f18f7d8764e9fb09382f350bc23713'), 'app/timbangan/retur_masuk/presentation/endpoints.py': ('100644', '48d524fbc42da6d3771a6d1d06a0c387d1ee1428'), 'app/timbangan/retur_masuk/presentation/serializers.py': ('100644', '244b811ff5f4db46e27afcca05f5806a966611d8'), 'app/timbangan/routes/pos.py': ('100644', '3bab0ace624c8ffe4e53fc9c37f3668d2b6b96cc'), 'app/timbangan/static/sw.js': ('100644', 'b44289c2f8d4313fd740ebdcbb3c5b669956d028'), 'app/timbangan/web.py': ('100644', 'aa091a30ee224bce84e7b47fe3318ad1a22e4c8b'), 'backend/src/bootstrap/mod.rs': ('100644', '13524df81d549f131b8da54f2d48b4d962ae90e1'), 'backend/src/business/services/retur_form.rs': ('100644', 'c17c6545144805f75da94910e1521f35f3d1993d'), 'backend/src/business/use_cases/retur_form.rs': ('100644', 'f755125c326edaef311594300ad10c0b1e1f8e6e'), 'backend/src/presentation/controllers/retur_form.rs': ('100644', 'f5f00f81c5475ede1876bf12cb512fa3000b5e0c'), 'backend/src/presentation/endpoints/retur_form.rs': ('100644', '4699313de626670040376ff2ef3e391d8fd39bfb'), 'contracts/openapi/retur-keluar-ui-v1.json': ('100644', '23b441b06fd59f981f368f07d09bc02b7ab782d2'), 'frontend/package.json': ('100644', '8654a830126b2b08507a3592dad7021ac5dbce69'), 'frontend/src/api/retur-keluar-generated.ts': ('100644', '8543e117f50e97c20cd21b2a80a89ed1c7a9f390'), 'frontend/src/api/retur-masuk.ts': ('100644', '6b9e1983871a2cf6022fd8eb9999a0469b950961'), 'frontend/src/app/main.tsx': ('100644', 'fe290e1878a9abda800c17f8475b16d1fb46a85b'), 'frontend/src/features/penimbangan/FirstForm.tsx': ('100644', 'c0c2f96e632a17b766561e8a99f4c6591e8b0f76'), 'frontend/src/features/retur-masuk/ReturnOutPage.test.tsx': ('100644', '48956229d4b05f92ccff6be578cda165aae8fd9c'), 'frontend/src/features/retur-masuk/ReturnPage.tsx': ('100644', 'e175ba40651c62e8953e7b1903624a6f8223d5c1'), 'tests/contracts/test_retur_worker.mjs': ('100644', '51282b57f1d085cc58ba3bc812db0585e8e34700'), 'tests/test_retur_keluar_ui.py': ('100644', '47cb4c280a5cbbe3d6bc6a401ee833c7cafba4ae')}
DELETED=[]
SCHEMA="0051_pengiriman_pk"
PG_IMAGE="postgres:18.6@sha256:e3d24f6906d0760bf4da0dae872415391ededefad23fd471c47dc53b0ddf3c42"
GATE_PATHS={".github/workflows/uji.yml","tests/private_settings/image_gate.py","tests/private_settings/image_fixture.py","tests/private_settings/test_image_gate.py"}
CONTEXT=["Dockerfile",".dockerignore","requirements.txt","hmu_dokumen","hmu_core","hmu_identitas","app","frontend","contracts","backend","rust-reader","migrations","scripts","docker","alembic.ini"]
PRODUCT={'app/timbangan/retur_masuk/business/use_cases.py': '923b93c6fdab0f8b5bb6dc2ba5c2d3d482f345e1235af508280fe5b4e2b43804', 'app/timbangan/retur_masuk/persistence/dao.py': '125e1cf89b600927889332b75b5ff0f3efad0942b1edec00ca21822f1e777789', 'app/timbangan/retur_masuk/persistence/rust_reader.py': '17a823904d77d219425696a6cf190a510f059516e043a2dd06de7d4246d76bcc', 'app/timbangan/retur_masuk/presentation/controllers.py': 'a71153f7667a4435014579d686ed15564fadfb54da7e4c5e72ffc80709d65f5d', 'app/timbangan/retur_masuk/presentation/endpoints.py': 'c9810037d690cc4fb37eada6be2ffb3cdb5b93cdbd1d81df627bf8de13ae58b8', 'app/timbangan/retur_masuk/presentation/serializers.py': '32bf5114772f8d125e6dc76618dc628a855d287875cc9345ccfb56d55d0b4e63', 'app/timbangan/routes/pos.py': '45b97730e5e4659072dd298dd19f15079f0ef31e6d41f3d5154a77930960cd15', 'app/timbangan/static/sw.js': 'f6a382029fdeaf0b796eb97e2733891723d2ad73a1e0b179c9a46392590a6a51', 'app/timbangan/web.py': '8e26438cfc612fcd87e611d4c7bc88c89f819faa98e1a878e1c2618b3b3d60cb', 'backend/src/bootstrap/mod.rs': '9e8ce3a512b12308ddc306087759173fb215a928ac779cd4506328df493d40b0', 'backend/src/business/services/retur_form.rs': 'aa98c16240ff25808a779d51ee3b05a5ae47f37035d3825cacf0b4ab0dd92f69', 'backend/src/business/use_cases/retur_form.rs': '3d26d6320decd0159c60796d1912bdbb3c9707e48ff150720ca735e52212313b', 'backend/src/presentation/controllers/retur_form.rs': 'ef7021942cff93cc0d04a05db33827a07a2234118927c980d60a24694a8479e3', 'backend/src/presentation/endpoints/retur_form.rs': '1c29c26c6d2f3ad30f37abcefd0734db0d92e26db9c2c97fe25ea3a3944bf6a7', 'contracts/openapi/retur-keluar-ui-v1.json': '0d4e97c2a0805432acc4fd40d46e67c6853e8e17fcbd78a9762e730debb76f7d', 'frontend/package.json': 'e960ae769f8831ba2641f9ea30d64639e7daff908bef243c40e81660d6d993d9', 'frontend/src/api/retur-keluar-generated.ts': 'c41d0a4f472762c213c39b95ffc0fe9697aced89a3d67425f753b7c8bbb46c05', 'frontend/src/api/retur-masuk.ts': 'c8d559cab0d42346117129a468d9a4b19c0d911933f6f02321a7169fe770ee93', 'frontend/src/app/main.tsx': 'e16782249f694b36f721875bc175eb1231b23b3cac676613dff067e5edf21022', 'frontend/src/features/penimbangan/FirstForm.tsx': '2a32daa2d64e859b01eff2bef0f3062c0b10cbdd0bdd3dbf3710e4512644d102', 'frontend/src/features/retur-masuk/ReturnOutPage.test.tsx': 'd6352e492d1bcd61057acbce1fa016b85e906d46fa95d190fc57eb5da34084f0', 'frontend/src/features/retur-masuk/ReturnPage.tsx': 'b6cbb4135352025ac754e79d893b7458b9254c4e9a939fd0878ec070958eb8bc', 'tests/contracts/test_retur_worker.mjs': 'ca664c3db691e4b9ea78d11bb03880db72349eb0a025ac64c981dc3701b6bed2', 'tests/test_retur_keluar_ui.py': '697ad7f64a90f4c7848989d71996f97e373ce1808985c32ce00a804e524f1a48'}
ASSETS={'baseline': [{'path': 'assets/canonical-C7HUOt5N.css', 'sha256': 'eafc6c16578414ec49866880aad0bb12d0bd51dfd58aff66eea13a3530822c06', 'bytes': 170249}, {'path': 'assets/index-CNuMjrjL.js', 'sha256': '71dec0631c2fc24ebcb19c0b6575509ed360c5f117d5e80e681c00b6d694c907', 'bytes': 511883}, {'path': 'index.html', 'sha256': '870482fded12eaad7b5be5cc3fedc217405d3fac39df6cd6f43e1069d86060d0', 'bytes': 777}], 'candidate': [{'path': 'assets/canonical-C7HUOt5N.css', 'bytes': 170249, 'sha256': 'eafc6c16578414ec49866880aad0bb12d0bd51dfd58aff66eea13a3530822c06'}, {'path': 'assets/index-C1ux8H-O.js', 'bytes': 517843, 'sha256': '59e1afd8a019c76301fd06f0a559d9c5907236a2315f5e1deed9748398d4c62b'}, {'path': 'index.html', 'bytes': 777, 'sha256': '379973e5cd73dddc1ea2f1dfc94ca09e673c8618349faff4f419c209baadde7f'}]}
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
    require(changed==set(PRODUCT)|GATE_PATHS|set(DELETED),"SOURCE_SCOPE_CHANGED")
    entries={}
    for raw in git("ls-tree","-r","-z","--full-tree",candidate).split(b"\0"):
        if raw:
            metadata,path=raw.split(b"\t",1);mode,kind,blob=metadata.decode().split()
            entries[path.decode()]=(mode,kind,blob)
    for path in DELETED:
        require(path not in entries,"DELETED_PRODUCT_RESTORED")
    for path,expected in PRODUCT.items():
        require(path in entries,"PRODUCT_PATH_MISSING")
        mode,kind,blob=entries[path];fixed_mode,fixed_blob=PRODUCT_IDENTITIES[path]
        require(mode==fixed_mode and kind=="blob","PRODUCT_MODE_CHANGED")
        require(sha(git("show",candidate+":"+path))==expected,"PRODUCT_HASH_CHANGED")
        require(blob==fixed_blob,"PRODUCT_BLOB_CHANGED")
    for path in GATE_PATHS:
        require(path in entries and entries[path][:2]==("100644","blob"),"TOOLING_MODE_CHANGED")
    require(git("show",BASE+":Dockerfile")==git("show",candidate+":Dockerfile"),"DOCKERFILE_CHANGED")
    return {"base":BASE,"image_commit":candidate,"product_anchor":ANCHOR,"product_files":len(PRODUCT)+len(DELETED),"tooling_overlay":sorted(GATE_PATHS)}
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
    path='/timbangan/timbang/RETUR_SUPPLIER';api='/timbangan/api/v1/retur-keluar/formulir/RETUR_SUPPLIER'
    react=kind=='candidate' and feature=='1'
    status,headers,html=client.request(path)
    require(status==200 and (header(headers,'X-TeraFlow-Frontend')=='react-retur-keluar-v1')==react,'FEATURE_SELECTION')
    status,headers,_=client.request(path+'?mode=native')
    require(status==200 and header(headers,'X-TeraFlow-Frontend') is None,'EXPLICIT_NATIVE_FALLBACK')
    status,headers,raw=client.request(api)
    if kind=='baseline':require(status==404,'ROLLBACK_API_NOT_ABSENT');return
    require(status==200,'RETUR_AUTH_READ');data=json.loads(raw)
    require(data['nama']==f'Operator Sintetis {company}' and data['akun']=='1','RETUR_ACTOR_SHAPE')
    form=data['formulir'];require(form['arah']=='RETUR_KELUAR' and form['jenis_kode']=='RETUR_SUPPLIER' and form['pihak_field']=='supplier_id' and form['pihak_label']=='Supplier' and not form['tara_isian'],'RETUR_COMMODITY')
    require({p['id']for p in form['pihak']}=={'1','2'},'RETUR_SUPPLIER_ORDER_SHAPE')
    require(header(headers,'X-TeraFlow-Form-Reader')==('laravel-rust-local/native-policy' if react else 'native'),'RETUR_READER_SELECTION')
    require(not any(k in raw.decode()for k in('password_hash','token_version')),'SECRET_FIELD_EXPOSED')
    if other:
        status,_,_=Client(client.origin,client.redactor).request(api,cookie=other)
        require(status==401,'FOREIGN_COMPANY_ACCEPTED')


@contextlib.contextmanager
def browser_origin(origin):
    # Service workers require a secure context. The standard loopback exception
    # is used without disabling TLS/certificate/security checks. This proxy can
    # only forward to an already owner-verified internal fixture application.
    require(isinstance(origin,FixtureOrigin),'UNVERIFIED_PROXY_UPSTREAM')
    upstream=urlsplit(clean_origin(origin));active=[]
    class Proxy(http.server.BaseHTTPRequestHandler):
        def log_message(self,*args):pass
        def forward(self):
            if not self.path.startswith('/') or self.path.startswith('//'):
                self.send_error(400);return
            try:size=int(self.headers.get('Content-Length','0'))
            except ValueError:self.send_error(400);return
            if not 0<=size<=65536:self.send_error(413);return
            body=self.rfile.read(size)if size else None
            headers={k:v for k,v in self.headers.items()if k.lower()not in('connection','transfer-encoding','host')}
            headers['Host']=self.headers.get('Host','127.0.0.1')
            connection=http.client.HTTPConnection(upstream.hostname,upstream.port,timeout=5)
            try:
                connection.request(self.command,self.path,body,headers);response=connection.getresponse();raw=response.read(5*1024*1024+1)
                if len(raw)>5*1024*1024:self.send_error(502);return
                self.send_response(response.status)
                for k,v in response.getheaders():
                    if k.lower()not in('content-length','transfer-encoding','connection'):self.send_header(k,v)
                self.send_header('Content-Length',str(len(raw)));self.end_headers()
                if self.command!='HEAD':self.wfile.write(raw)
            finally:connection.close()
        do_GET=forward;do_HEAD=forward;do_POST=forward
    server=http.server.ThreadingHTTPServer(('127.0.0.1',0),Proxy);server.daemon_threads=True
    thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
    try:
        require(server.server_address[0]=='127.0.0.1','PUBLIC_BROWSER_BIND')
        yield 'http://127.0.0.1:'+str(server.server_address[1])
    finally:
        server.shutdown();server.server_close();thread.join(timeout=5)
        require(not thread.is_alive(),'BROWSER_PROXY_NOT_STOPPED')

def browser_smoke(origin,password,redactor):
    # Only new image/runtime + actual service-worker cold reload, no Save.
    from playwright.sync_api import sync_playwright,expect
    writes=[];errors=[]
    with browser_origin(origin) as loopback,sync_playwright()as pw:
        browser=pw.chromium.launch()
        try:
            ctx=browser.new_context(viewport={'width':390,'height':844},service_workers='allow')
            page=ctx.new_page();page.on('pageerror',lambda e:errors.append(str(e)))
            page.on('request',lambda r:writes.append(urlsplit(r.url).path)if r.method not in('GET','HEAD','OPTIONS')else None)
            page.goto(loopback+'/timbangan/masuk?next=%2Ftimbangan%2Fpengaturan',timeout=20000)
            page.locator('[name=username]').fill('fixture-operator');page.locator('[name=sandi]').fill(password)
            page.get_by_role('button',name='Masuk',exact=True).click();page.wait_for_url(loopback+'/timbangan/pengaturan',timeout=15000)
            page.goto(loopback+'/timbangan/timbang/RETUR_SUPPLIER',timeout=20000)
            expect(page.get_by_role('button',name='Simpan timbang pertama',exact=True)).to_be_enabled(timeout=15000)
            page.get_by_role('combobox',name='Supplier',exact=True).fill(f'Pemasok Sintetis C1 A')
            page.get_by_role('listbox',name='Supplier',exact=True).get_by_role('option',name='Pemasok Sintetis C1 A',exact=False).click()
            page.get_by_label('Berat truk kosong',exact=True).fill('1.900')
            page.get_by_label('Nomor polisi',exact=True).fill('UJI123AB');page.get_by_label('Nama sopir',exact=True).fill('Sopir sintetis')
            key=page.locator('[name=kunci]').input_value()
            page.evaluate('navigator.serviceWorker.ready')
            page.wait_for_function("async()=>{for(const name of await caches.keys()){if(!name.endsWith('-form-1'))continue;const c=await caches.open(name);const r=await c.match(location.origin+location.pathname);if(r&&(await r.text()).includes('data-simpan-luring'))return true;}return false;}",timeout=20000)
            page.wait_for_function('!!navigator.serviceWorker.controller',timeout=10000)
            # IndexedDB persistence must settle before intentionally losing connectivity.
            page.wait_for_function("""async expected=>{const names=await indexedDB.databases();if(!names.some(d=>d.name==='timbangan-luring-v2'))return false;return await new Promise(resolve=>{const request=indexedDB.open('timbangan-luring-v2',1);request.onerror=()=>resolve(false);request.onsuccess=()=>{const db=request.result;const tx=db.transaction('draf','readonly');const rows=tx.objectStore('draf').getAll();rows.onsuccess=()=>{const ok=rows.result.some(r=>r.kunci===expected.key&&r.data.some(p=>p[0]==='berat_kg'&&p[1]==='1.900')&&r.data.some(p=>p[0]==='nomor_polisi'&&p[1]==='UJI123AB')&&r.data.some(p=>p[0]==='supplier_id'&&p[1]==='1'));tx.oncomplete=()=>{db.close();resolve(ok);};};tx.onerror=()=>{db.close();resolve(false);};};});}""",arg={'key':key},timeout=10000)
            ctx.set_offline(True);page.reload(wait_until='domcontentloaded',timeout=20000)
            expect(page.locator('body')).to_have_attribute('data-salinan-luring','1')
            expect(page.locator('[name=berat_kg]')).to_have_value('1.900',timeout=10000)
            expect(page.locator('[name=kunci]')).to_have_value(key)
            expect(page.locator('[name=nomor_polisi]')).to_have_value('UJI123AB')
            expect(page.locator('[name=supplier_id]')).to_have_value('1')
            require(not errors,'BROWSER_PAGE_ERROR')
            require(writes.count('/timbangan/masuk')==1 and set(writes)<={'/timbangan/masuk','/timbangan/monitoring/aktivitas','/timbangan/api/v1/barang-masuk/periksa-isian'},'UNEXPECTED_BROWSER_WRITE')
            for c in ctx.cookies():redactor.add(c['value'])
            return {'engine':'chromium','viewport':390,'real_login':True,'cold_offline_reload':True,'same_draft_key':True,'raw_weight_preserved':True,'vehicle_preserved':True,'supplier_preserved':True,'save_not_repeated':True,'page_errors':0,'loopback_proxy_private':True}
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
                fields={"DATABASE_URL":f"postgresql+asyncpg://fixture:{pw}@fixture-pg:5432/{name}","HMU_COMPANY_ID":str(company),"HMU_RUANG_DATA":f"00000000-0000-0000-0000-{company:012d}","HMU_SESI_LAMA_SAMPAI":"0","TF_GATE_OWNER":owner,"TF_GATE_LOGIN_PASSWORD":login_password,"TIMBANGAN_SECRET_KEY":session,"SECRET_KEY":session,"TIMBANGAN_ADMIN_PASSWORD":"","PRODUKSI_API_URL":"","PRODUKSI_WEB_URL":"","PRODUKSI_API_TOKEN":"","INTERNAL_API_TOKEN":"","CONSOLE_WEBSITE_URL":"","KLEDO_API_KEY":"","TERAFLOW_RUST_MASTER":"0","APP_TIMEZONE":"Asia/Jakarta","PORT":"8080","HTTP_PROXY":"","HTTPS_PROXY":"","http_proxy":"","https_proxy":""}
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
                if feature is not None:args+=["--env","TERAFLOW_REACT_RETUR_KELUAR="+feature,"--env","TERAFLOW_RUST_RETUR_KELUAR="+feature]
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
                    for api in("/timbangan/api/v1/retur-keluar/formulir/RETUR_SUPPLIER",):
                        status,_,_=client.request(api);require(status==(404 if kind=="baseline"else 401),"ANONYMOUS_GATE")
                    client.login(login_password)
                    probe_operator(client,kind,feature,company,other)
                    row={"company":company,"stage":stage,"commit":ref,"feature":feature,"health":True,"assets":True,"real_http_login":True,"retur_read_smoke":True}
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
            cycle(1,"candidate",None) # One new default-off image check; no duplicate UI/writer suite.
            for company in(1,2):
                cycle(company,"candidate","1",cookies[3-company],smoke=company==1)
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
    receipt={"status":"NOT_RUN","base":BASE,"candidate":a.candidate,"product_anchor":ANCHOR,"gate_code_sha256":sha(Path(__file__).read_bytes()),"fixture_code_sha256":sha(Path(__file__).with_name("image_fixture.py").read_bytes()),"image_build_pass":False,"image_startup_pass":False,"image_rollback_pass":False,"smoke_pass":False,"images":{},"cycles":[],"cleanup":{"not_created":True},"full_ci":False,"publish_or_deploy":False,"production":False,"migration_chain_proven":False,"fixture_postgres":"18.6 digest-pinned; private Retur parity proof used17.12","reused_ui_cases":"1b7187c outgoing Retur product: 7 outgoing +5 affected incoming HTTP/serializer, 2 outgoing +4 affected incoming UI,3 Rust direction tests,1 outgoing worker; PG17.12 two companies16checks, WebKit390/1280,Native Save/retry one supplier ticket,origin-stopped recovery. Exact image and Chromium startup/offline remain new","reused_postgres_cases":"Native writer source AST-identical; no Save repeated in image gate"}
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
