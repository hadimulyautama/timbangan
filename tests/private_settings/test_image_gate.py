"""Operator gate delta only; no Docker, PostgreSQL, browser, or remote calls."""
import ast,copy,hashlib,importlib.util,json,os,shlex,stat,subprocess,sys,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
import yaml
P=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location("operator_gate",P/"image_gate.py")
g=importlib.util.module_from_spec(spec);spec.loader.exec_module(g)
REPO=Path(os.getenv("OPERATOR_GATE_REPO",".")).resolve()
QA=os.getenv("OPERATOR_GATE_QA")or subprocess.check_output(["git","rev-parse","HEAD"],cwd=REPO,text=True).strip()
IDENTITY={**os.environ,"GIT_AUTHOR_NAME":"Private Fixture Guard","GIT_AUTHOR_EMAIL":"fixture@invalid","GIT_COMMITTER_NAME":"Private Fixture Guard","GIT_COMMITTER_EMAIL":"fixture@invalid"}
def git(*args,input=None,env=None):return subprocess.check_output(["git",*args],cwd=REPO,input=input,env=env or IDENTITY)
def changed(path,data,parent=None):
    with tempfile.TemporaryDirectory(prefix="operator-guard-")as tmp:
        env={**IDENTITY,"GIT_INDEX_FILE":str(Path(tmp)/"index")}
        git("read-tree",QA,env=env)
        blob=git("hash-object","-w","--stdin",input=data).decode().strip()
        git("update-index","--add","--cacheinfo","100644,"+blob+","+path,env=env)
        tree=git("write-tree",env=env).decode().strip()
        return git("commit-tree",tree,"-p",parent or g.BASE,input=b"Private negative operator gate fixture\n").decode().strip()
def workflow(ref):
    value=yaml.safe_load(git("show",ref+":.github/workflows/uji.yml"))
    if True in value:value["on"]=value.pop(True)
    return value
def selected(doc,event,ref,scope,attempt="1"):
    values={"github.event_name":event,"github.ref":ref,"inputs.cakupan":scope,"github.run_attempt":attempt}
    answer=[]
    for name,job in doc["jobs"].items():
        expr=job["if"].removeprefix("${{").removesuffix("}}").strip().replace("&&"," and ").replace("||"," or ")
        for key,value in values.items():expr=expr.replace(key,repr(value))
        tree=ast.parse(expr,mode="eval")
        allowed=(ast.Expression,ast.BoolOp,ast.And,ast.Or,ast.Compare,ast.Eq,ast.Constant)
        if not all(isinstance(node,allowed)for node in ast.walk(tree)):raise AssertionError("unrecognized workflow condition")
        if eval(compile(tree,"<bounded-workflow>","eval"),{"__builtins__":{}}):answer.append(name)
    return answer
class OperatorManifestDelta(unittest.TestCase):
    def test_frozen_40_product_files_and_four_tooling_paths(self):
        self.assertEqual(g.source(REPO,QA)["product_files"],40)
        self.assertEqual(len(g.GATE_PATHS),4)
    def test_wrong_parent_fails(self):
        candidate=git("commit-tree",git("rev-parse",QA+"^{tree}").decode().strip(),"-p",QA,input=b"Invalid private parent\n").decode().strip()
        with self.assertRaisesRegex(g.GateError,"BASE_PARENT_CHANGED"):g.source(REPO,candidate)
    def test_changed_product_blob_fails(self):
        path=next(iter(g.PRODUCT));candidate=changed(path,git("show",QA+":"+path)+b"\n# unauthorized delta\n")
        with self.assertRaisesRegex(g.GateError,"PRODUCT_HASH_CHANGED"):g.source(REPO,candidate)
    def test_extra_path_fails(self):
        with self.assertRaisesRegex(g.GateError,"SOURCE_SCOPE_CHANGED"):g.source(REPO,changed("docs/not-in-operator-manifest.txt",b"synthetic"))
class OperatorWorkflowDelta(unittest.TestCase):
    def test_only_first_manual_operator_job_matches(self):
        doc=workflow(QA);ref="refs/heads/codex/teraflow-operator-exact311-20261213"
        self.assertEqual(selected(doc,"workflow_dispatch",ref,"operator-image"),["operator-image"])
        for event,r,attempt in[("push",ref,"1"),("workflow_dispatch","refs/heads/main","1"),("workflow_dispatch",ref,"2")]:
            self.assertEqual(selected(doc,event,r,"operator-image",attempt),[])
        base=workflow(g.BASE)
        self.assertEqual({k:v for k,v in doc["jobs"].items()if k!="operator-image"},base["jobs"])
        self.assertEqual(doc["on"]["push"],base["on"]["push"]);self.assertNotIn("pull_request",doc["on"])
        before=base["on"]["workflow_dispatch"]["inputs"];after=doc["on"]["workflow_dispatch"]["inputs"]
        self.assertEqual(after["cakupan"]["default"],before["cakupan"]["default"])
        self.assertEqual(after["padiflow_ref"],before["padiflow_ref"])
        self.assertEqual(after["cakupan"]["options"],before["cakupan"]["options"]+["operator-image"])
        job=doc["jobs"]["operator-image"]
        self.assertEqual(job["timeout-minutes"],50);self.assertEqual(job["permissions"],{"contents":"read"})
        self.assertFalse(job["concurrency"]["cancel-in-progress"])
        guard=next(step for step in job["steps"]if step.get("name")=="Verify exact current base and reviewed product before setup")
        self.assertIn(g.BASE,guard["run"]);self.assertIn("refs/remotes/origin/main",guard["run"])
        setup=next(step for step in job["steps"]if step.get("uses")=="actions/setup-python@v5")
        self.assertEqual(setup["with"]["python-version"],"3.11.18")
        identity=next(step for step in job["steps"]if step.get("name")=="Verify exact gate interpreter")
        self.assertLess(job["steps"].index(setup),job["steps"].index(identity));self.assertLess(job["steps"].index(identity),job["steps"].index(guard))
        argv=shlex.split(identity["run"]);self.assertEqual(argv[:2],["python","-c"]);self.assertEqual(len(argv),3)
        result=subprocess.run([sys.executable,"-B","-c",argv[2]],capture_output=True,text=True,timeout=5)
        exact=sys.version_info[:3]==(3,11,18)
        self.assertEqual(result.returncode,0 if exact else 2)
        self.assertEqual(json.loads(result.stdout)["status"],"EXACT_RUNNER_PYTHON"if exact else"BLOCKED_WRONG_RUNNER_PYTHON")
        lifecycle=next(step for step in job["steps"]if"--execute"in step.get("run",""))
        self.assertEqual(lifecycle["id"],"operator_lifecycle")
        staging=next(step for step in job["steps"]if step.get("id")=="artifact_gate")
        self.assertEqual(staging["if"],"${{ always() && (steps.operator_lifecycle.outcome == 'success' || steps.operator_lifecycle.outcome == 'failure' || steps.operator_lifecycle.outcome == 'cancelled') }}")
        command=next(s["run"]for s in job["steps"]if"--execute"in s.get("run",""))
        self.assertIn("--budget 2400",command);self.assertEqual(g.Budget(2400,clock=lambda:100).seconds(10),10)
        upload=next(s for s in job["steps"]if s.get("uses")=="actions/upload-artifact@v4")
        self.assertEqual(upload["with"]["retention-days"],1);self.assertEqual(g.ARTIFACT_AGGREGATE,262144)
        self.assertTrue(any(s.get("if")=="always()"and"--cleanup-only"in s.get("run","")for s in job["steps"]))
class FakeClient:
    def __init__(self,kind="candidate",feature="1",company=1,wrong_company=False):
        self.kind=kind;self.feature=feature;self.company=company;self.wrong_company=wrong_company
        self.origin="http://127.0.0.1:8080";self.redactor=g.Redactor();self.calls=[]
    def request(self,path,cookie=None):
        self.calls.append((path,cookie))
        if cookie:return 401,{},b"{}"
        if "/api/v1/"not in path:
            react=self.kind=="candidate"and self.feature=="1"and"mode=native"not in path
            return 200,({"X-TeraFlow-Frontend":"react-operator-v1"}if react else{}),b"antrean-assets/assets/test.js"
        if self.kind=="baseline":return 404,{},b"{}"
        truck="/antrean/truk"in path
        if"?q="in path:return 200,{"X-TeraFlow-Antrean-Reader":"native"},b'{"total":1}'
        company=3-self.company if self.wrong_company else self.company
        payload={"nama":f"Operator Sintetis {self.company}","akun":"1",("baris"if truck else"rows"):[{"kode":f"FIXTURE-C{company}-KEEP"}]}
        return 200,{("X-TeraFlow-Antrean-Reader"if truck else"X-TeraFlow-Riwayat-Reader"):"laravel-rust"},json.dumps(payload).encode()
class OperatorProbeDelta(unittest.TestCase):
    def test_both_routes_flags_two_companies_and_foreign_cookie(self):
        for company in(1,2):
            for kind,feature in[("baseline",None),("candidate",None),("candidate","0"),("candidate","1")]:
                client=FakeClient(kind,feature,company)
                with patch.object(g,"Client",lambda *a,**kw:client):g.probe_operator(client,kind,feature,company,"foreign-cookie")
                self.assertTrue(all(not cookie or cookie=="foreign-cookie"for _,cookie in client.calls))
    def test_success_does_not_accept_other_company_rows(self):
        with self.assertRaisesRegex(g.GateError,"OPERATOR_TENANT_ROWS"):g.probe_operator(FakeClient(wrong_company=True),"candidate","1",1)
ROOT=P
class FakeDocker:
    def __init__(self,answer="fixture|fixture_admin|180006|on",failure=False):self.answer=answer;self.failure=failure;self.calls=[]
    def run(self,*args,**kwargs):
        self.calls.append((args,kwargs))
        assert args[0]=="exec" and kwargs["cap"] in (5,10)
        with tempfile.TemporaryDirectory(prefix="tf-operator-auth-delta-") as tmp:
            temporary=Path(tmp)
            for name in ("psql","createdb"):
                f=temporary/name
                f.write_text('#!/bin/sh\n[ "$PGPASSWORD" = "synthetic-only-password" ] || { printf "password authentication failed: withheld-fixture\\n" >&2; exit 2; }\n[ "$PGCONNECT_TIMEOUT" = "2" ] || exit 3\ncase "$0" in *psql) [ "$PGOPTIONS" = "-c statement_timeout=2000 -c default_transaction_read_only=on" ] || exit 3; printf "%s\\n" "$SYNTHETIC_RESULT";; *createdb) [ "$PGOPTIONS" = "-c statement_timeout=2000" ] || exit 3;; esac\n')
                f.chmod(0o700)
            env={**os.environ,"PATH":tmp+os.pathsep+os.environ["PATH"],"POSTGRES_PASSWORD":"wrong-synthetic"if self.failure else"synthetic-only-password","SYNTHETIC_RESULT":self.answer}
            i=1
            while args[i]=="--env":
                key,value=args[i+1].split("=",1);env[key]=value;i+=2
            assert args[i]=="owned-pg"
            command=args[i+1:]
            result=subprocess.run(command,env=env,capture_output=True,text=True,timeout=kwargs["cap"])
        assert not temporary.exists()
        if result.returncode:
            e=g.GateError("COMMAND_FAILED",exit_code=result.returncode,diagnostic_tail=result.stderr);e.command_kind="docker_exec";raise e
        return 0,result.stdout.strip()
class AuthenticatedDelta(unittest.TestCase):
    def test_real_shell_auth_readonly_identity_and_no_secret_arguments(self):
        d=FakeDocker();r=g.postgres_authenticated_barrier(d,"owned-pg")
        self.assertTrue(r["authenticated_sql"]and r["readonly"]);self.assertEqual(r["version_num"],180006)
        args,kw=d.calls[0];self.assertNotIn("synthetic-only-password",repr(args));self.assertEqual(kw["cap"],5)
        for flag in ("-X","-w","ON_ERROR_STOP=1","127.0.0.1","fixture_admin"):self.assertIn(flag,args)
    def test_wrong_role_database_version_or_readonly_fails_closed(self):
        for answer in ("other|fixture_admin|180006|on","fixture|other|180006|on","fixture|fixture_admin|170012|on","fixture|fixture_admin|180006|off","fixture|fixture_admin|180006|on\nsecret"):
            with self.subTest(answer=answer),self.assertRaisesRegex(g.GateError,"POSTGRES_PROBE_IDENTITY_VERSION_READONLY"):
                g.postgres_authenticated_barrier(FakeDocker(answer),"owned-pg")
    def test_authenticated_create_database_fixed_tcp_and_name_guard(self):
        d=FakeDocker();g.create_fixture_database(d,"owned-pg","tf_settings_012345abcdef_c1")
        args,kw=d.calls[0];self.assertIn("127.0.0.1",args);self.assertIn("--maintenance-db=fixture_admin",args);self.assertEqual(kw["cap"],10)
        for name in ("postgres","tf_settings_012345abcdef_c3","tf_settings_012345abcdef_c1;echo secret"):
            with self.subTest(name=name),self.assertRaisesRegex(g.GateError,"INVALID_FIXTURE_DATABASE_NAME"):g.create_fixture_database(d,"owned-pg",name)
        self.assertEqual(len(d.calls),1)
    def test_first_failed_sql_is_durable_redacted_and_not_overwritten_by_cleanup(self):
        receipt={"status":"RUNNING","stage":"postgres_authenticated_sql"}
        with tempfile.TemporaryDirectory(prefix="tf-operator-receipt-delta-") as tmp:
            out=Path(tmp)
            try:g.postgres_authenticated_barrier(FakeDocker(failure=True),"owned-pg")
            except g.GateError as exc:g.record_first_failure(out,receipt,exc)
            first=json.loads((out/"receipt.json").read_text())
            self.assertEqual(first["failure_detail"]["first_command_stderr"]["classification"],"PG_AUTH_FAILED")
            receipt["stage"]="cleanup";g.record_first_failure(out,receipt,g.GateError("OWNED_CLEANUP_FAILED"))
            final=json.loads((out/"receipt.json").read_text())
            self.assertEqual(final["failure_detail"],first["failure_detail"]);self.assertEqual(final["failure_code"],"COMMAND_FAILED")
            self.assertNotIn("withheld-fixture",json.dumps(final));self.assertNotIn("synthetic-only-password",json.dumps(final))
            self.assertFalse((out/"receipt.json.tmp").exists());self.assertEqual(stat.S_IMODE((out/"receipt.json").stat().st_mode),0o600)
        self.assertFalse(out.exists())
    def test_stderr_whitelist_does_not_release_original_unknown_or_known_output(self):
        for tail,want in [("createdb: error: source database \"private-tenant\" is being accessed by other users", "PG_TEMPLATE_BUSY"),("server closed the connection unexpectedly password=secret","PG_BOOTSTRAP_TRANSITION"),("unrecognized secret=http://private.invalid", "UNCLASSIFIED"),("", "NOT_AVAILABLE")]:
            r=g.first_stderr_safe(tail);self.assertEqual(r["classification"],want)
            for sensitive in ("private-tenant","password=secret","private.invalid"):self.assertNotIn(sensitive,json.dumps(r))
    def test_artifact_accepts_bounded_safe_barrier_and_failure_fields(self):
        with tempfile.TemporaryDirectory(prefix="tf-operator-artifact-delta-") as tmp:
            out=Path(tmp);r={"status":"FAILED","stage":"database_c1_create","postgres_barrier":{"authenticated_sql":True,"readonly":True}}
            g.record_first_failure(out,r,g.GateError("COMMAND_FAILED",exit_code=1,diagnostic_tail='source database "private" is being accessed'))
            prepared=g.prepare_artifacts(out);self.assertLess(prepared["uncompressed_bytes"],262144)
            self.assertEqual(prepared["files"],["receipt.json"])
        self.assertFalse(out.exists())
    def test_fixture_precedes_build_and_first_failure_precedes_cleanup(self):
        s=(ROOT/"image_gate.py").read_text();tree=ast.parse(s)
        execute=next(n for n in tree.body if isinstance(n,ast.FunctionDef)and n.name=="execute")
        e=ast.get_source_segment(s,execute)
        self.assertLess(e.index('wait_for_postgres(d,db)'),e.index('postgres_authenticated_barrier(d,db)'))
        self.assertLess(e.index('postgres_authenticated_barrier(d,db)'),e.index('create_fixture_database(d,db,name)'))
        self.assertLess(e.index('create_fixture_database(d,db,name)'),e.index('for kind,ref in'))
        self.assertLess(e.index('record_first_failure(out,receipt,exc)'),e.index('receipt["cleanup"]=owned.cleanup()'))
        def fingerprint(name):return fingerprint_source(s,name)
        expected={'source': '09b3591a91cd444a13546948dc253fd465501bfe44fdd2290bc5975d20fa93cf', 'materialize': '7edfe1cd79e2a5a180039873a9ffdbc4b704e0a02de1402ffe07cfd5ef1de567', 'wait_for_postgres': '28ab68268fdc7c2fc28ffa0fae5aea11cdc4061552d0b972ead281f52d2a9310', 'Budget': '9e58a93e2c7554f81837ea5d5942aa4944917eae65e8a2582a5edca67b146a4c', 'Docker': '923ef54fa7fb0a831fb5387b5efd3541033c686317d338c0b908741641efd482', 'Owned': '9d37dbf8fb2657039e5f1418951749d8b9f5d8bde57d8340dddc00d5ffac9eb9', 'probe_operator': 'ee3c033fd90624f1a8ab2036569cc6ca6c125acc5f5e6821d6e02e2987dc790f', 'browser_smoke': 'a432b4825880f7fa21e96ded3fc9fd329be3f61c71bc2633056bd65dadb268c7'}
        for name,want in expected.items():self.assertEqual(fingerprint(name),want)
        self.assertEqual(hashlib.sha256((ROOT/'image_fixture.py').read_bytes()).hexdigest(),"064e66a5b99eaa5b4db1ac1294b441d120fad0fa7de6747dc1cf92cd11a42c57")

def fingerprint_source(text,name,node=None):
    if node is None:node=next(n for n in ast.parse(text).body if isinstance(n,(ast.FunctionDef,ast.ClassDef))and n.name==name)
    # Exact approved source text, independent of Python AST serialization fields.
    segment=ast.get_source_segment(text,node)
    if segment is None:raise AssertionError("source segment unavailable")
    return hashlib.sha256(segment.encode()).hexdigest()
class PortableFingerprintDelta(unittest.TestCase):
    def test_observed_311_shape_and_312_shape_keep_exact_source_hash(self):
        text=(ROOT/"image_gate.py").read_text()
        for name in ("source","materialize","wait_for_postgres","Budget","Docker","Owned","probe_operator","browser_smoke"):
            node=next(n for n in ast.parse(text).body if isinstance(n,(ast.FunctionDef,ast.ClassDef))and n.name==name)
            legacy=copy.deepcopy(node)
            for child in ast.walk(legacy):
                if hasattr(child,"type_params"):delattr(child,"type_params")
            self.assertEqual(fingerprint_source(text,name,node),fingerprint_source(text,name,legacy))
            if name=="source":self.assertEqual(fingerprint_source(text,name,legacy),"09b3591a91cd444a13546948dc253fd465501bfe44fdd2290bc5975d20fa93cf")
    def test_changed_parent_guard_source_is_not_accepted(self):
        text=(ROOT/"image_gate.py").read_text()
        changed=text.replace('parents==[BASE]','parents==[BASE,BASE]',1)
        self.assertNotEqual(changed,text)
        self.assertNotEqual(fingerprint_source(changed,"source"),"09b3591a91cd444a13546948dc253fd465501bfe44fdd2290bc5975d20fa93cf")

if __name__=="__main__":unittest.main()
