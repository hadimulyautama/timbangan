"""Bounded image gate only. Own-account product anchor8fbf47a stays frozen.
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

BASE='fdaea1d74c3927c082215310f920e5282c5b03f8'
ANCHOR='8fbf47a0b7efeab00a3534e1ffaf67a41327e4a0' # Label only; no private Git-object dependency.
BASE_TREE="1da67d858ae0335206f39c3a35a7c8c51d592214"
PRODUCT_IDENTITIES={'app/timbangan/pengaturan/presentation/akun.py': ('100644', 'f8a44ffd3c0355b73ec6f180d8766aeaebb7bdbd'), 'app/timbangan/pengaturan/presentation/controllers.py': ('100644', '478c2224bb161eb10e3815e48c9d144d4a0ec841'), 'app/timbangan/pengaturan/presentation/endpoints.py': ('100644', '8226e1891882514e5339e4e1edb8cb865f1dd91f'), 'app/timbangan/routes/master.py': ('100644', '75482dc4d83df19bbf404363133aa13b92acf770'), 'app/timbangan/web.py': ('100644', 'da24dae6b640d35e819be9deacf166d77769c30e'), 'backend/src/bootstrap/mod.rs': ('100644', '0f30fe704a6c6d43c5e5aa92c361338588e26029'), 'backend/src/business/models/akun.rs': ('100644', '91dafb41145ae71122a67ef86c41297d706abaec'), 'backend/src/business/models/mod.rs': ('100644', '7724bde8a28e28b799a00d010ada206486839246'), 'backend/src/business/ports/akun.rs': ('100644', '2ee60db55bd8c83146a40c1cf144e412c63dd8b1'), 'backend/src/business/ports/mod.rs': ('100644', '7724bde8a28e28b799a00d010ada206486839246'), 'backend/src/business/services/akun.rs': ('100644', '9989115fe0024f9724446c9ca70722796bcd68d9'), 'backend/src/business/services/mod.rs': ('100644', 'ef75a712be140eaa2c81f4752bda66519e5e843d'), 'backend/src/business/use_cases/akun.rs': ('100644', '2ae00b205054d9420398b8604948509693dd08f5'), 'backend/src/business/use_cases/mod.rs': ('100644', '7724bde8a28e28b799a00d010ada206486839246'), 'backend/src/persistence/dao/akun.rs': ('100644', 'f80d7031faac437e4e0bdfbb25a1888ff949df3c'), 'backend/src/persistence/dao/mod.rs': ('100644', '7724bde8a28e28b799a00d010ada206486839246'), 'backend/src/persistence/repositories/akun.rs': ('100644', 'e8cc6f0a226a220268c3d2f84cd355d8de9534b1'), 'backend/src/persistence/repositories/mod.rs': ('100644', '7724bde8a28e28b799a00d010ada206486839246'), 'backend/src/presentation/controllers/akun.rs': ('100644', 'bf9d2328d49d060b93b66d0dd2d1de13166edb72'), 'backend/src/presentation/controllers/mod.rs': ('100644', '7724bde8a28e28b799a00d010ada206486839246'), 'backend/src/presentation/endpoints/akun.rs': ('100644', 'cd1e0c172479aed00f4fc829895c46189d811727'), 'backend/src/presentation/endpoints/mod.rs': ('100644', '7724bde8a28e28b799a00d010ada206486839246'), 'contracts/openapi/pengaturan-akun-v1.json': ('100644', '5e51a0614e36156a6e0111e064cfa8c696ee2cba'), 'frontend/package.json': ('100644', '4c4c1e8e1fde8359f80aad038a3cebbbef666e5a'), 'frontend/src/api/pengaturan-akun-generated.ts': ('100644', '6bdfa48fdf4db3d37c0ec8d1430f442e71ece2d0'), 'frontend/src/api/pengaturan-akun.ts': ('100644', '609bb46de6f08fcf41d8068002911f4fa07bedd2'), 'frontend/src/app/main.tsx': ('100644', '7719678a97bd02018fbe12f18e958218d50fd362'), 'frontend/src/components/TeraFlowShell.test.tsx': ('100644', '59e2548d7ade6a9605db3f570a84fdcbe358a349'), 'frontend/src/components/TeraFlowShell.tsx': ('100644', 'fa03b1afcde6e2ff81e1dbb066c9f3a80c6b99a3'), 'frontend/src/features/pengaturan/AccountPage.test.tsx': ('100644', 'd992890e71ae9c22c34f6f954faadde7a90841f8'), 'frontend/src/features/pengaturan/AccountPage.tsx': ('100644', '30f15b072c7cb0f4b71a9e984f6fc870865429a6'), 'frontend/src/features/pengaturan/SettingsRoute.test.tsx': ('100644', 'c0a689ce4e8a093cde4561157f5e5ac67fbd6952'), 'frontend/src/features/pengaturan/SettingsRoute.tsx': ('100644', '58bda7a2519d66cf505424d53bed700279f69e86')}
SCHEMA="0051_pengiriman_pk"
PG_IMAGE="postgres:18.6@sha256:e3d24f6906d0760bf4da0dae872415391ededefad23fd471c47dc53b0ddf3c42"
GATE_PATHS={".github/workflows/uji.yml","tests/private_settings/image_gate.py","tests/private_settings/image_fixture.py","tests/private_settings/test_image_gate.py"}
CONTEXT=["Dockerfile",".dockerignore","requirements.txt","hmu_dokumen","hmu_core","hmu_identitas","app","frontend","contracts","backend","rust-reader","migrations","scripts","docker","alembic.ini"]
PRODUCT={'app/timbangan/pengaturan/presentation/akun.py': '8392bf6e842531cf0fe6c431879a51b303869f76057bab5e7f3f2a11ab8dd606', 'app/timbangan/pengaturan/presentation/controllers.py': '4f6a69dc6a5dc2ddda9910e6bc23e25092b6ee7b08d5e6fb42b883b6effd5792', 'app/timbangan/pengaturan/presentation/endpoints.py': '891361219ca0ab756569fe9346e62ff7aa46c53c69560379e557d20cfc301450', 'app/timbangan/routes/master.py': '1efada54e69bd3b4e13db30810c1892f529b7535bda3738efe9a97d91ac0fdb6', 'app/timbangan/web.py': '6c7ee8f7603217001a6d5290d9730bd37689d79ead5cc316a073e79a481c0030', 'backend/src/bootstrap/mod.rs': '8b1fad3f189f2a5e9bf83783baecbc7dd2de5fb26e9ea6621bf388f6c28e33e0', 'backend/src/business/models/akun.rs': 'bd02f803345b843fc50f5217a4f391734d5e8fcac9ebdb36120e4dfc7747d60a', 'backend/src/business/models/mod.rs': '1941cf3d1d1b57435092b8011f8f8ebeda9c5f90c99e41cf7365b2bd268bc7c3', 'backend/src/business/ports/akun.rs': 'a1040550fbda7027c80df3bde6ed5d02029dda453f3426b207ee5bba643eb391', 'backend/src/business/ports/mod.rs': '1941cf3d1d1b57435092b8011f8f8ebeda9c5f90c99e41cf7365b2bd268bc7c3', 'backend/src/business/services/akun.rs': '2052b9d17c2f8c5f5bcde7f25b96304d9839b5d9b0f2442b94bc94aaa715ae46', 'backend/src/business/services/mod.rs': '4582101a98150d1db94b4f314ca937a9dfaecbfef213fbf368fff6089ccfb9db', 'backend/src/business/use_cases/akun.rs': 'f3589b78d95d1cd3121df3898863458742ae04da89d5e77a6b655f809153fdf6', 'backend/src/business/use_cases/mod.rs': '1941cf3d1d1b57435092b8011f8f8ebeda9c5f90c99e41cf7365b2bd268bc7c3', 'backend/src/persistence/dao/akun.rs': 'aabe236f23516fb6bb088c47057d934c27c584ea02c6ab94d07bacf69c4a37aa', 'backend/src/persistence/dao/mod.rs': '1941cf3d1d1b57435092b8011f8f8ebeda9c5f90c99e41cf7365b2bd268bc7c3', 'backend/src/persistence/repositories/akun.rs': '484af8e4ae278cfd0ed9683757830618aad7d54c07dba4257068d652284f39f2', 'backend/src/persistence/repositories/mod.rs': '1941cf3d1d1b57435092b8011f8f8ebeda9c5f90c99e41cf7365b2bd268bc7c3', 'backend/src/presentation/controllers/akun.rs': 'b0b41460aaff8dc48243a286bd018bc901ca8c9b869892a08547e6d8cdd832fa', 'backend/src/presentation/controllers/mod.rs': '1941cf3d1d1b57435092b8011f8f8ebeda9c5f90c99e41cf7365b2bd268bc7c3', 'backend/src/presentation/endpoints/akun.rs': 'ab43f00a7134e4be2ca09c34a6bc32a234ef098adbcb301397b38dc605076949', 'backend/src/presentation/endpoints/mod.rs': '1941cf3d1d1b57435092b8011f8f8ebeda9c5f90c99e41cf7365b2bd268bc7c3', 'contracts/openapi/pengaturan-akun-v1.json': '55d6ef8a0aa48cb0784f9939b98747edfa42d6e40e54236f6c0d9933f7f65303', 'frontend/package.json': '0a4c575e62cb55b35cc2e5794df858d04631d1b64abdb94af33bbb2fec22d0b8', 'frontend/src/api/pengaturan-akun-generated.ts': '62df8e286cba2639793042386a59e26b0505dd209c2fc48f03b6ab1508128078', 'frontend/src/api/pengaturan-akun.ts': 'fc931af80cf079f260ff4388b4cdb80378a7a092d666d88e823d811a4da8eab9', 'frontend/src/app/main.tsx': 'c794c1215f4861314fa1dd29fc2fef6a477a316e27737a18b0008f1fb380d040', 'frontend/src/components/TeraFlowShell.test.tsx': '3faf108f78aa2f9c6993b4404a6836c8d5f4d0d3eb2117a51d64c213971966db', 'frontend/src/components/TeraFlowShell.tsx': 'dc8fa297ff4e4e0a275a4dc57012621dae02145a1a2cf9b601b979a8f7e191b4', 'frontend/src/features/pengaturan/AccountPage.test.tsx': '48ddfc548320159ce172e8ef3ea4580b7d062a511e5275a36525ec6663e461f6', 'frontend/src/features/pengaturan/AccountPage.tsx': '2b49329b5656d43fb0cfea47fc777a938dc746a031af131e016a0885abd84250', 'frontend/src/features/pengaturan/SettingsRoute.test.tsx': '9681f632c5ae7ba1c028d9d6dce63d5e602d24113b67faff2880efda2bb8726b', 'frontend/src/features/pengaturan/SettingsRoute.tsx': '40ce7d8c01a0822a965b0923e4d6b056ec2850b14aefd9d66693f8379b1e58f5'}
ASSETS={'candidate': [{'path': 'assets/canonical-BXE2r3oj.css', 'bytes': 162887, 'sha256': '39337fb94246e88dfa455a12c840f51cd8d0c494331b823063e9187b07c539c5'}, {'path': 'assets/index-BD3klHY-.js', 'bytes': 445489, 'sha256': 'bedd41bd8da86dd54df5e5e5e0078ce8dc89ef41da18c90fa771935c3edf4a5b'}, {'path': 'assets/theme-B_ecSGai.css', 'bytes': 231940, 'sha256': '6004d2158f6bbb6a7b9713eebad53cba203f145c48a64aa701b7ae979a75333f'}, {'path': 'index.html', 'bytes': 777, 'sha256': 'cc0bcb839ca1bb56abdead35bdafa5b5fb842af4470d35568bdd5b2d4debe885'}], 'baseline': [{'path': 'assets/canonical-BXE2r3oj.css', 'bytes': 162887, 'sha256': '39337fb94246e88dfa455a12c840f51cd8d0c494331b823063e9187b07c539c5'}, {'path': 'assets/index-8xJCPvCB.js', 'bytes': 436492, 'sha256': 'accd32c6377054492a4f27dec02a0b4db9f205f019858b58d72773fd9dbb52b5'}, {'path': 'assets/theme-B_ecSGai.css', 'bytes': 231940, 'sha256': '6004d2158f6bbb6a7b9713eebad53cba203f145c48a64aa701b7ae979a75333f'}, {'path': 'index.html', 'bytes': 777, 'sha256': '3b82420480c9e67cc713419f1c09a0800cb04236a1f58880c8e93805dbb75392'}]}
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
def browser_smoke(origin,password,redactor):
    # One image-bound login/landing only; prior responsive suites are reused.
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
            page.goto(origin+"/timbangan/pengaturan?bagian=akun",wait_until="load",timeout=20000)
            page.get_by_role("button",name="Simpan akun",exact=True).wait_for(state="visible",timeout=15000)
            require(page.locator('form[action="/timbangan/akun"]').count()==1 and page.locator("#menu-timbang").count()==1,"BROWSER_ACCOUNT_FORM")
            response=page.request.get(origin+"/timbangan/api/v1/pengaturan/akun")
            require(response.status==200 and response.headers.get("x-teraflow-reader")=="laravel-rust","BROWSER_ACCOUNT_READER")
            require(not page.evaluate("document.documentElement.scrollWidth>innerWidth"),"BROWSER_OVERFLOW")
            require(not errors,"BROWSER_PAGE_ERROR")
            require(writes.count("/timbangan/masuk")==1 and set(writes)<={"/timbangan/masuk","/timbangan/monitoring/aktivitas"},"UNEXPECTED_BROWSER_WRITE")
            for c in ctx.cookies():redactor.add(c["value"])
            return {"engine":"webkit","viewport":390,"real_login":True,"own_account":True,"page_errors":0,"other_ui_suites_repeated":False}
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
    return summary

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
            receipt["stage"]="network_create"
            d.run("network","create","--internal","--label","hmu.fixture.owner="+owner,network)
            pg_env=private/"pg.env";private_file(pg_env,"POSTGRES_USER=fixture\nPOSTGRES_PASSWORD="+pw+"\nPOSTGRES_DB=fixture_admin\n")
            receipt["stage"]="postgres_start"
            d.run("run","--detach","--name",db,"--label","hmu.fixture.owner="+owner,"--network",network,"--network-alias","fixture-pg","--memory","256m","--memory-swap","256m","--cpus","1","--tmpfs","/var/lib/postgresql:rw,noexec,nosuid,size=536870912","--env-file",str(pg_env),PG_IMAGE,"postgres","-c","shared_buffers=16MB","-c","max_connections=12","-c","jit=off")
            receipt["stage"]="postgres_ready"
            for _ in range(60):
                code,_=d.run("exec",db,"pg_isready","-U","fixture","-d","fixture_admin",check=False,cap=5)
                if not code:break
                time.sleep(.5)
            else:raise GateError("POSTGRES_START_TIMEOUT")
            envs={}
            for company in(1,2):
                name=f"tf_settings_{owner}_c{company}"
                receipt["stage"]=f"database_c{company}_create"
                d.run("exec",db,"createdb","-U","fixture",name)
                fields={"DATABASE_URL":f"postgresql+asyncpg://fixture:{pw}@fixture-pg:5432/{name}","HMU_COMPANY_ID":str(company),"HMU_RUANG_DATA":f"00000000-0000-0000-0000-{company:012d}","HMU_SESI_LAMA_SAMPAI":"0","TF_GATE_OWNER":owner,"TF_GATE_LOGIN_PASSWORD":login_password,"TIMBANGAN_SECRET_KEY":session,"SECRET_KEY":session,"TIMBANGAN_ADMIN_PASSWORD":"","PRODUKSI_API_URL":"","PRODUKSI_WEB_URL":"","PRODUKSI_API_TOKEN":"","INTERNAL_API_TOKEN":"","CONSOLE_WEBSITE_URL":"","KLEDO_API_KEY":"","APP_TIMEZONE":"Asia/Jakarta","PORT":"8080","HTTP_PROXY":"","HTTPS_PROXY":"","http_proxy":"","https_proxy":""}
                env=private/f"company-{company}.env";private_file(env,"\n".join(k+"="+v for k,v in fields.items())+"\n");envs[company]=env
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
                if feature is not None:args+=["--env","TERAFLOW_REACT_PENGATURAN_AKUN="+feature]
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
                    api="/timbangan/api/v1/pengaturan/akun"
                    status,_,_=client.request(api);require(status==(404 if kind=="baseline"else 401),"ANONYMOUS_GATE")
                    client.login(login_password);status,headers,html=client.request("/timbangan/pengaturan?bagian=akun")
                    react=kind=="candidate"and feature=="1"
                    require(status==200 and (header(headers,"X-TeraFlow-Frontend")=="react-pengaturan-v1")==react,"FEATURE_SELECTION")
                    if react:require(b"pengaturan.css" in html and b"antrean-assets/assets/"in html,"REACT_HTML_ASSETS")
                    status,account_headers,raw=client.request(api)
                    if kind=="candidate":
                        require(status==200 and header(account_headers,"X-TeraFlow-Reader")=="laravel-rust","ACCOUNT_AUTH_READ")
                        profile=json.loads(raw);require(profile["nama"]==f"Operator Sintetis {company}"and profile["profil"]["username"]=="fixture-operator"and profile["profil"]["akun"]==profile["akun"]and not any(k in raw.decode()for k in ("password_hash","token_version")),"ACCOUNT_COMPANY_SHAPE")
                        if other:
                            status,_,_=Client(origin,redactor).request(api,cookie=other);require(status==401,"FOREIGN_COMPANY_ACCEPTED")
                        status,headers,_=client.request("/timbangan/pengaturan?bagian=akun&mode=native")
                        require(status==200 and header(headers,"X-TeraFlow-Frontend")is None,"EXPLICIT_NATIVE_FALLBACK")
                    else:require(status==404,"ROLLBACK_API_NOT_ABSENT")
                    row={"company":company,"stage":stage,"commit":ref,"feature":feature,"health":True,"assets":True,"real_http_login":True,"own_account_smoke":True}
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
            if "failure_detail"not in receipt:receipt["failure_detail"]=failure_summary(exc,receipt.get("stage","setup"))
            raise
        finally:
            receipt["cleanup"]=owned.cleanup()
            require(receipt["cleanup"]["all_owned_absent"],"OWNED_CLEANUP_FAILED")
def write_receipt(out,receipt):
    raw=json.dumps(receipt,indent=2)+"\n";require(len(raw.encode())<=131072,"RECEIPT_TOO_LARGE")
    (out/"receipt.json").write_text(raw)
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
    "receipt.json":{"status","base","candidate","product_anchor","gate_code_sha256","fixture_code_sha256","image_build_pass","image_startup_pass","image_rollback_pass","smoke_pass","images","cycles","cleanup","full_ci","publish_or_deploy","production","migration_chain_proven","fixture_postgres","reused_ui_cases","reused_postgres_cases","source","failure_code","stage","failure_detail"},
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
    receipt={"status":"NOT_RUN","base":BASE,"candidate":a.candidate,"product_anchor":ANCHOR,"gate_code_sha256":sha(Path(__file__).read_bytes()),"fixture_code_sha256":sha(Path(__file__).with_name("image_fixture.py").read_bytes()),"image_build_pass":False,"image_startup_pass":False,"image_rollback_pass":False,"smoke_pass":False,"images":{},"cycles":[],"cleanup":{"not_created":True},"full_ci":False,"publish_or_deploy":False,"production":False,"migration_chain_proven":False,"fixture_postgres":"18.6 digest-pinned; prior catalogue proof used17.12","reused_ui_cases":18,"reused_postgres_cases":69}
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
        receipt["status"]="FAILED";receipt["failure_code"]=exc.code if isinstance(exc,GateError)else type(exc).__name__
        if "failure_detail"not in receipt:receipt["failure_detail"]=failure_summary(exc,receipt.get("stage","setup"))
        (a.out/"diagnostic-tail.log").write_text(redactor.text(process.first_failure_tail or getattr(exc,"diagnostic_tail",None)or process.last_tail))
        exitcode=1
    finally:write_receipt(a.out,receipt)
    print(json.dumps({k:receipt[k]for k in["status","candidate","image_build_pass","image_startup_pass","image_rollback_pass","production"]}))
    return exitcode
if __name__=="__main__":raise SystemExit(main())
