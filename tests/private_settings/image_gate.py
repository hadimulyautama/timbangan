"""Bounded Retur first-weigh image gate. Product 7ebde20 stays frozen.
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

BASE='094966befc8e85aa8f46aa99cf7dc83ef310c604'
ANCHOR='7ebde20fd1a24ee358e56e98f643b596bffff657'
BASE_TREE='a8d7cfd704d50bf8b7f2826f3b42f9229bfc6497'
PRODUCT_IDENTITIES={'app/timbangan/retur_masuk/__init__.py': ('100644', 'e69de29bb2d1d6434b8b29ae775ad8c2e48c5391'), 'app/timbangan/retur_masuk/business/__init__.py': ('100644', 'e69de29bb2d1d6434b8b29ae775ad8c2e48c5391'), 'app/timbangan/retur_masuk/business/use_cases.py': ('100644', '783899618cc9394fc59f53f723d710c4d13b47f0'), 'app/timbangan/retur_masuk/persistence/__init__.py': ('100644', 'e69de29bb2d1d6434b8b29ae775ad8c2e48c5391'), 'app/timbangan/retur_masuk/persistence/dao.py': ('100644', '157cfca8912602e896d9db2bfbafaaf8b9b2af62'), 'app/timbangan/retur_masuk/persistence/repositories.py': ('100644', '285bfd7cd6af082b68e5da14ba63dce5303fcdfc'), 'app/timbangan/retur_masuk/persistence/rust_reader.py': ('100644', 'a495d360c415b2f47fa2dbf4da0bf8db9029db00'), 'app/timbangan/retur_masuk/presentation/__init__.py': ('100644', 'e69de29bb2d1d6434b8b29ae775ad8c2e48c5391'), 'app/timbangan/retur_masuk/presentation/controllers.py': ('100644', 'a8a9153fcf3182208a36b4e45f374df1a7cbaf73'), 'app/timbangan/retur_masuk/presentation/endpoints.py': ('100644', '19827d9ceb8c83f927d0550b49d884a4a430f83f'), 'app/timbangan/retur_masuk/presentation/serializers.py': ('100644', 'f24d32c59a4918a3003d5e5fd1d7614b92c3db35'), 'app/timbangan/routes/pos.py': ('100644', '8133c0c96b9adf244bde4948a56faf9de7848bd0'), 'app/timbangan/static/sw.js': ('100644', '6f2b81d2e551727927fe827817c7e158d312754b'), 'app/timbangan/web.py': ('100644', 'a5e4e4ce5c586d05f3a1f1efd1d6c48b4abe7d79'), 'backend/src/bootstrap/mod.rs': ('100644', '259c0081f20e60f3e800c038d9f6741e791776ac'), 'backend/src/business/models/mod.rs': ('100644', '7cd6ccf9a74eac7a9658b753fe68e265b56f493b'), 'backend/src/business/models/retur_form.rs': ('100644', 'e18b314c391d89d1f36e157f6489af0547c2c873'), 'backend/src/business/ports/mod.rs': ('100644', '7cd6ccf9a74eac7a9658b753fe68e265b56f493b'), 'backend/src/business/ports/retur_form.rs': ('100644', '3678267b1b218759e555cf60734e3df58379c717'), 'backend/src/business/services/mod.rs': ('100644', 'c8a702a48b06c0d5ec8fe1a899ec36378e381efe'), 'backend/src/business/services/retur_form.rs': ('100644', '1c11989925fcf0b52b560af69f6d93bf9c3a69ee'), 'backend/src/business/use_cases/mod.rs': ('100644', '7cd6ccf9a74eac7a9658b753fe68e265b56f493b'), 'backend/src/business/use_cases/retur_form.rs': ('100644', 'd9103dbeae6721880fa8fa7fbf1210f582929615'), 'backend/src/persistence/dao/mod.rs': ('100644', '7cd6ccf9a74eac7a9658b753fe68e265b56f493b'), 'backend/src/persistence/dao/retur_form.rs': ('100644', '0fd73ccfc528b2863b4bc3f803a14d9e485ea464'), 'backend/src/persistence/repositories/mod.rs': ('100644', '7cd6ccf9a74eac7a9658b753fe68e265b56f493b'), 'backend/src/persistence/repositories/retur_form.rs': ('100644', '9f1f16c801d7061fe3f3da75a75c365550566572'), 'backend/src/presentation/controllers/mod.rs': ('100644', '7cd6ccf9a74eac7a9658b753fe68e265b56f493b'), 'backend/src/presentation/controllers/retur_form.rs': ('100644', '6dbdd3821f6d44b49258621a4628e037bfaf7977'), 'backend/src/presentation/endpoints/mod.rs': ('100644', '7cd6ccf9a74eac7a9658b753fe68e265b56f493b'), 'backend/src/presentation/endpoints/retur_form.rs': ('100644', '89c522a526df01feed8b1b02a626717884e876d7'), 'contracts/openapi/retur-masuk-ui-v1.json': ('100644', '3501ba8272e1a228c2157951ded55cb9484405f7'), 'frontend/package.json': ('100644', 'b871487399a3280acab52a25ad308071c97e673a'), 'frontend/src/api/retur-masuk-generated.ts': ('100644', '25102f779cb058240913c0c0ba7dc0e5f3dd9daa'), 'frontend/src/api/retur-masuk.ts': ('100644', 'd728c59bae6b76c2a66bf28641bd550ccdb9bec3'), 'frontend/src/app/main.tsx': ('100644', 'fd27d248aec8cc34c08b4758be58e63c30027f18'), 'frontend/src/features/barang-masuk/SupplierChoice.tsx': ('100644', '1da49acb2c312f4bde2e3af6e472b599cae0cfc1'), 'frontend/src/features/penimbangan/FirstForm.tsx': ('100644', '6b9850bac2b48876d10342ce45e6181ebfa69532'), 'frontend/src/features/retur-masuk/ReturnPage.test.tsx': ('100644', '8931faaccd56e4419c60141c50db5780b2bec6a4'), 'frontend/src/features/retur-masuk/ReturnPage.tsx': ('100644', '4ada87c14c4b2074c6319a45641fc4b45cc962fc'), 'tests/contracts/test_retur_worker.mjs': ('100644', '6a64c565abf0d850edda7fcbf431f225d5d09561'), 'tests/test_retur_masuk_ui.py': ('100644', '00d6f78411eacaeef5fd436798b2857b583d7ec9')}
DELETED=[]
SCHEMA="0051_pengiriman_pk"
PG_IMAGE="postgres:18.6@sha256:e3d24f6906d0760bf4da0dae872415391ededefad23fd471c47dc53b0ddf3c42"
GATE_PATHS={".github/workflows/uji.yml","tests/private_settings/image_gate.py","tests/private_settings/image_fixture.py","tests/private_settings/test_image_gate.py"}
CONTEXT=["Dockerfile",".dockerignore","requirements.txt","hmu_dokumen","hmu_core","hmu_identitas","app","frontend","contracts","backend","rust-reader","migrations","scripts","docker","alembic.ini"]
PRODUCT={'app/timbangan/retur_masuk/__init__.py': 'e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855', 'app/timbangan/retur_masuk/business/__init__.py': 'e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855', 'app/timbangan/retur_masuk/business/use_cases.py': 'f7c172f033421f5aec249da0fe8e7475964a2dc803fe4dd8ad910cd5642f9796', 'app/timbangan/retur_masuk/persistence/__init__.py': 'e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855', 'app/timbangan/retur_masuk/persistence/dao.py': 'e8ba98f444abb55fb1088f5b4ffbf8e77d3a7ba74c1457063349da4f058f93f4', 'app/timbangan/retur_masuk/persistence/repositories.py': '0eee1f628dd0602ff16bf3cfb6f8f8bf4340eba8e2aae135d6beb3e7fb40d25e', 'app/timbangan/retur_masuk/persistence/rust_reader.py': 'c48ff05062e2fb2bab54bc72d94807ceb1c4003bfe4783dbb24391d26bb7d9df', 'app/timbangan/retur_masuk/presentation/__init__.py': 'e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855', 'app/timbangan/retur_masuk/presentation/controllers.py': '99b51fec35a97cb4d23aa4424c7c8a9d4946f5b5c903da1dc15774e69a5355bd', 'app/timbangan/retur_masuk/presentation/endpoints.py': '639a93b2bb02a9ab612024aa68e9f2f61af742f197a5e7351a3c129aebf22636', 'app/timbangan/retur_masuk/presentation/serializers.py': 'a4dbb8c4141ad586a01f0b513f4033fb239c2b7f5e629b09a70f79094c22f0bd', 'app/timbangan/routes/pos.py': 'c90bf738f07d6483c030caec8ddb22a0887967f7117ae6f65493e6c395f11a00', 'app/timbangan/static/sw.js': 'e118d67cf6a71624f7850967f01f462e46b6cf11f8df9367458ff94ffb206190', 'app/timbangan/web.py': 'ae6c887b43fae00ec0fb8b64af773114f75644eb5651a952d93f08b257d78749', 'backend/src/bootstrap/mod.rs': '379bfb9ee41b9d9a18322d85e963f409af3f988c6a723d950e7deb299d57148b', 'backend/src/business/models/mod.rs': '5d28d07e03d77a6fa0ce740b121946cbb67a70d83e9f4b46c49abcb5ffbfa33f', 'backend/src/business/models/retur_form.rs': '437be386cd3798bf6c3c6953af31328516582a91fad8c7ecfbc197b0dda3e2f4', 'backend/src/business/ports/mod.rs': '5d28d07e03d77a6fa0ce740b121946cbb67a70d83e9f4b46c49abcb5ffbfa33f', 'backend/src/business/ports/retur_form.rs': '2db86a4a89e6269119a82b50387f49763d01c95d480c19099b32e0009f718dfe', 'backend/src/business/services/mod.rs': '9c5ba082b3e2e998a9bf4885082058f308c3e6941ec8465f744a9add9d305a10', 'backend/src/business/services/retur_form.rs': 'bdd6beefcf9437688e64ca9c193ff702f4799a5a74be4f72ff3867f127a9bb19', 'backend/src/business/use_cases/mod.rs': '5d28d07e03d77a6fa0ce740b121946cbb67a70d83e9f4b46c49abcb5ffbfa33f', 'backend/src/business/use_cases/retur_form.rs': '03d2d4f46fefeacdee0850a6806ebae44e335645eb8ee16d111194b392872004', 'backend/src/persistence/dao/mod.rs': '5d28d07e03d77a6fa0ce740b121946cbb67a70d83e9f4b46c49abcb5ffbfa33f', 'backend/src/persistence/dao/retur_form.rs': 'd5aea2e8bf908e4b632916588ba44b3348fc473424ef7b492d411c9446b62e2e', 'backend/src/persistence/repositories/mod.rs': '5d28d07e03d77a6fa0ce740b121946cbb67a70d83e9f4b46c49abcb5ffbfa33f', 'backend/src/persistence/repositories/retur_form.rs': '6d36d246f4c248e36dd5f88491037b615fae094150bc00770f5aebcf6c6e988f', 'backend/src/presentation/controllers/mod.rs': '5d28d07e03d77a6fa0ce740b121946cbb67a70d83e9f4b46c49abcb5ffbfa33f', 'backend/src/presentation/controllers/retur_form.rs': 'f940151c45abbf5c813ff974cf78b8d32c6c28dfcea97d02d3ce5b1e49ed46ba', 'backend/src/presentation/endpoints/mod.rs': '5d28d07e03d77a6fa0ce740b121946cbb67a70d83e9f4b46c49abcb5ffbfa33f', 'backend/src/presentation/endpoints/retur_form.rs': 'cfaa8401d1942b1316f813de676118074a20774429fb2a0fb68a26d280af1743', 'contracts/openapi/retur-masuk-ui-v1.json': '007436c107d4e709b76a93a737069fb8ef26b3ac032c13fdae494183f260347e', 'frontend/package.json': '389d32c6e040ecd92092685cfb315001bceac79101f02bfae65c7a3a0b340b4d', 'frontend/src/api/retur-masuk-generated.ts': '03263603bcac6c2de1833ba53164fc2974467e9c9d49035582c20cb9d43af4c7', 'frontend/src/api/retur-masuk.ts': '773a5b92382d4e579929d8d43ec84f373a6720ebd410a10a6ea7fd66349d28f5', 'frontend/src/app/main.tsx': '859b39735259f320065be99bfa1e92026ee0cf8bfd44c2102597266a13f311e7', 'frontend/src/features/barang-masuk/SupplierChoice.tsx': '86964e40a98776abcfd93ea4257aba310abe1a90f46b031e7dc63baab81d91c7', 'frontend/src/features/penimbangan/FirstForm.tsx': '41f39df8fa62795039e7a9a720a50a0d8af24ddb15b254ca5ba8a32518590ab6', 'frontend/src/features/retur-masuk/ReturnPage.test.tsx': '52151940cd12af01fb77cc9792022a8aca4a713b0a402c6e07907a99213e92ae', 'frontend/src/features/retur-masuk/ReturnPage.tsx': '7162abaf34031cda55ae2ccee5a71378908d737b3f8fc37b7c5bc62f6be4ce5b', 'tests/contracts/test_retur_worker.mjs': 'a2ee9bcc29859961483fa4f6b374b23de06a6c60d78dd820650a823370d037c2', 'tests/test_retur_masuk_ui.py': '66a8433d2eb5a6500078d8aa50230909ee22b818c579a019ab7e021b8d8e6935'}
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
    path='/timbangan/timbang/RETUR_PELANGGAN';api='/timbangan/api/v1/retur-masuk/formulir/RETUR_PELANGGAN'
    react=kind=='candidate' and feature=='1'
    status,headers,html=client.request(path)
    require(status==200 and (header(headers,'X-TeraFlow-Frontend')=='react-retur-masuk-v1')==react,'FEATURE_SELECTION')
    status,headers,_=client.request(path+'?mode=native')
    require(status==200 and header(headers,'X-TeraFlow-Frontend') is None,'EXPLICIT_NATIVE_FALLBACK')
    status,headers,raw=client.request(api)
    if kind=='baseline':require(status==404,'ROLLBACK_API_NOT_ABSENT');return
    require(status==200,'RETUR_AUTH_READ');data=json.loads(raw)
    require(data['nama']==f'Operator Sintetis {company}' and data['akun']=='1','RETUR_ACTOR_SHAPE')
    form=data['formulir'];require(form['arah']=='RETUR_MASUK' and form['jenis_kode']=='RETUR_PELANGGAN' and form['pihak_field']=='supplier_id' and not form['tara_isian'],'RETUR_COMMODITY')
    require({p['id']for p in form['pihak']}=={'1','2'},'RETUR_CUSTOMER_ORDER_SHAPE')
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
            page.goto(loopback+'/timbangan/timbang/RETUR_PELANGGAN',timeout=20000)
            expect(page.get_by_role('button',name='Simpan timbang pertama',exact=True)).to_be_enabled(timeout=15000)
            page.get_by_role('combobox',name='Pelanggan',exact=True).fill(f'Pemilik Sintetis C1 A')
            page.get_by_role('listbox',name='Pelanggan',exact=True).get_by_role('option',name='Pemilik Sintetis C1 A',exact=False).click()
            page.get_by_label('Berat truk bermuatan',exact=True).fill('13.600,125')
            page.get_by_label('Nomor polisi',exact=True).fill('UJI123AB');page.get_by_label('Nama sopir',exact=True).fill('Sopir sintetis')
            key=page.locator('[name=kunci]').input_value()
            page.evaluate('navigator.serviceWorker.ready')
            page.wait_for_function("async()=>{for(const name of await caches.keys()){if(!name.endsWith('-form-1'))continue;const c=await caches.open(name);const r=await c.match(location.origin+location.pathname);if(r&&(await r.text()).includes('data-simpan-luring'))return true;}return false;}",timeout=20000)
            page.wait_for_function('!!navigator.serviceWorker.controller',timeout=10000)
            # IndexedDB persistence must settle before intentionally losing connectivity.
            page.wait_for_function("""async expected=>{const names=await indexedDB.databases();if(!names.some(d=>d.name==='timbangan-luring-v2'))return false;return await new Promise(resolve=>{const request=indexedDB.open('timbangan-luring-v2',1);request.onerror=()=>resolve(false);request.onsuccess=()=>{const db=request.result;const tx=db.transaction('draf','readonly');const rows=tx.objectStore('draf').getAll();rows.onsuccess=()=>{const ok=rows.result.some(r=>r.kunci===expected.key&&r.data.some(p=>p[0]==='berat_kg'&&p[1]==='13.600,125')&&r.data.some(p=>p[0]==='nomor_polisi'&&p[1]==='UJI123AB')&&r.data.some(p=>p[0]==='supplier_id'&&p[1]==='1'));tx.oncomplete=()=>{db.close();resolve(ok);};};tx.onerror=()=>{db.close();resolve(false);};};});}""",arg={'key':key},timeout=10000)
            ctx.set_offline(True);page.reload(wait_until='domcontentloaded',timeout=20000)
            expect(page.locator('body')).to_have_attribute('data-salinan-luring','1')
            expect(page.locator('[name=berat_kg]')).to_have_value('13.600,125',timeout=10000)
            expect(page.locator('[name=kunci]')).to_have_value(key)
            expect(page.locator('[name=nomor_polisi]')).to_have_value('UJI123AB')
            expect(page.locator('[name=supplier_id]')).to_have_value('1')
            require(not errors,'BROWSER_PAGE_ERROR')
            require(writes.count('/timbangan/masuk')==1 and set(writes)<={'/timbangan/masuk','/timbangan/monitoring/aktivitas','/timbangan/api/v1/barang-masuk/periksa-isian'},'UNEXPECTED_BROWSER_WRITE')
            for c in ctx.cookies():redactor.add(c['value'])
            return {'engine':'chromium','viewport':390,'real_login':True,'cold_offline_reload':True,'same_draft_key':True,'raw_weight_preserved':True,'vehicle_preserved':True,'customer_preserved':True,'save_not_repeated':True,'page_errors':0,'loopback_proxy_private':True}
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
                if feature is not None:args+=["--env","TERAFLOW_REACT_RETUR_MASUK="+feature,"--env","TERAFLOW_RUST_RETUR_MASUK="+feature]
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
                    for api in("/timbangan/api/v1/retur-masuk/formulir/RETUR_PELANGGAN",):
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
    receipt={"status":"NOT_RUN","base":BASE,"candidate":a.candidate,"product_anchor":ANCHOR,"gate_code_sha256":sha(Path(__file__).read_bytes()),"fixture_code_sha256":sha(Path(__file__).with_name("image_fixture.py").read_bytes()),"image_build_pass":False,"image_startup_pass":False,"image_rollback_pass":False,"smoke_pass":False,"images":{},"cycles":[],"cleanup":{"not_created":True},"full_ci":False,"publish_or_deploy":False,"production":False,"migration_chain_proven":False,"fixture_postgres":"18.6 digest-pinned; private Retur parity proof used17.12","reused_ui_cases":"7ebde20 Retur product: 5 HTTP/serializer,4 Retur UI +4 affected Jasa regression,2Rust prefix,1worker; PG17.12 two companies24checks, WebKit390/1280 and final focus/placeholder, Native Save/retry one ticket, origin-stopped recovery. Reuse unchanged scopes; exact image and Chromium startup/offline remain new","reused_postgres_cases":"Native writer source AST-identical; no Save repeated in image gate"}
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
