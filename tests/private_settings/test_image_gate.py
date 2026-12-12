"""New gate wiring tests only: no application suite, database or image."""
import copy,io,json,os,signal,subprocess,sys,tarfile,tempfile,time,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).parent))
import image_gate as g
import image_fixture as fixture

class GuardTests(unittest.TestCase):
    def rejected(self,code,fn,*args):
        with self.assertRaises(g.GateError)as cm:fn(*args)
        self.assertEqual(cm.exception.code,code)
    def test_only_local_origins(self):
        self.assertEqual(g.clean_origin("http://127.0.0.1:12345/"),"http://127.0.0.1:12345")
        for x in ["https://127.0.0.1:12","http://localhost:12","http://example.org:12","http://a:b@127.0.0.1:12","http://127.0.0.1:12/other","http://127.0.0.1:12?x=1"]:
            with self.subTest(origin=x):self.rejected("NON_FIXTURE_ORIGIN",g.clean_origin,x)
    def test_remote_docker_refused(self):
        for x in ["tcp://127.0.0.1:2375","ssh://fixture","unix:///tmp/docker.sock\n"]:
            with self.subTest(endpoint=x):self.rejected("REMOTE_DOCKER_REFUSED",g.local_endpoint,x)
    def test_budget_reserves_cleanup(self):
        now=[100.]
        b=g.Budget(300,lambda:now[0]);self.assertEqual(b.seconds(900),210)
        now[0]=310;self.rejected("GATE_DEADLINE",b.seconds,1)
        self.rejected("BUDGET_OUT_OF_RANGE",g.Budget,2401)
    def test_secret_redaction_and_output_cap(self):
        r=g.Redactor();r.add("cookie/secret");r.add("password?")
        out=r.text("cookie/secret cookie%2Fsecret password? postgresql+asyncpg://name:unknown@fixture/db")
        self.assertNotIn("secret",out);self.assertNotIn("unknown",out);self.assertNotIn("password?",out)
        self.assertEqual(len(r.text("x"*20000)),16384)
    def test_fixture_guard_accepts_only_two_owned_databases(self):
        env={"TF_GATE_OWNER":"abcdef012345","HMU_COMPANY_ID":"1","DATABASE_URL":"postgresql+asyncpg://fixture:synthetic@fixture-pg:5432/tf_settings_abcdef012345_c1","HMU_RUANG_DATA":"00000000-0000-0000-0000-000000000001"}
        with patch.dict(os.environ,env,clear=True):self.assertEqual(fixture.guard()[1],1)
        for key,value in [("DATABASE_URL",env["DATABASE_URL"].replace("fixture-pg","production")),("HMU_COMPANY_ID","2"),("TF_GATE_OWNER","wrong"),("HMU_RUANG_DATA","wrong")]:
            with self.subTest(key=key),patch.dict(os.environ,{**env,key:value},clear=True),self.assertRaises((AssertionError,ValueError)):fixture.guard()
    def test_constants_bind_seventeen_products_and_assets(self):
        self.assertEqual(len(g.PRODUCT),17)
        self.assertEqual(len(g.PG_IMAGE.split("sha256:")[1]),64)
        for k in("baseline","candidate"):
            self.assertEqual(len(g.ASSETS[k]),4)
            self.assertEqual([a["path"]for a in g.ASSETS[k]],sorted(a["path"]for a in g.ASSETS[k]))
        self.assertNotEqual(g.ASSETS["baseline"],g.ASSETS["candidate"])
        self.assertIn("docker",g.CONTEXT)
    def test_asset_mismatch_fails(self):
        self.rejected("IMAGE_ASSET_MISMATCH",g.matches_assets,g.ASSETS["baseline"],g.ASSETS["candidate"])
    def test_drift_and_only_expected_login_delta(self):
        before={"company":1,"tables":{"canary":"same"},"schema":"same","canary_kg":"800.125","login_records":[{"id":1}]}
        after=copy.deepcopy(before);after["login_records"].append({"id":2})
        g.same_snapshot(before,after,1)
        for key,value,code in [("company",2,"FIXTURE_COMPANY_CHANGED"),("tables",{},"FIXTURE_DATA_OR_SCHEMA_DRIFT"),("schema","new","FIXTURE_DATA_OR_SCHEMA_DRIFT"),("canary_kg","800.124","FIXTURE_MASS_DRIFT"),("login_records",[{"id":9},{"id":2}],"UNEXPECTED_AUTH_AUDIT_DRIFT")]:
            with self.subTest(key=key):self.rejected(code,g.same_snapshot,before,{**after,key:value},1)
    def test_nonzero_inspect_is_not_automatically_absent(self):
        self.assertTrue(g.absent_resource(1,"Error: No such object: fixture"))
        self.assertTrue(g.absent_resource(1,"Error: network fixture not found"))
        self.assertFalse(g.absent_resource(1,"Cannot connect to Docker daemon"))
        self.assertFalse(g.absent_resource(0,"No such object"))
    def test_fixture_environment_file_permissions(self):
        with tempfile.TemporaryDirectory()as t:
            p=Path(t)/"fixture.env";g.private_file(p,"SYNTHETIC=only\n")
            self.assertEqual(p.stat().st_mode&0o777,0o600)

class SourceTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.repo=Path(self.tmp.name)
        self.git("init","-q");self.git("config","user.name","Synthetic Gate");self.git("config","user.email","fixture@example.invalid")
        (self.repo/"Dockerfile").write_text("FROM scratch\n");(self.repo/"value.txt").write_text("baseline")
        self.commit();self.base=self.git("rev-parse","HEAD").strip();self.base_tree=self.git("rev-parse","HEAD^{tree}").strip()
        (self.repo/"value.txt").write_text("candidate")
        for path in g.GATE_PATHS:
            p=self.repo/path;p.parent.mkdir(parents=True,exist_ok=True);p.write_text("synthetic tooling")
        self.commit();self.anchor=self.git("rev-parse","HEAD").strip()
        blob=self.git("rev-parse","HEAD:value.txt").strip()
        self.settings=patch.multiple(g,BASE=self.base,BASE_TREE=self.base_tree,ANCHOR="f"*40,PRODUCT={"value.txt":g.sha(b"candidate")},PRODUCT_IDENTITIES={"value.txt":("100644",blob)})
        self.settings.start()
    def tearDown(self):self.settings.stop();self.tmp.cleanup()
    def git(self,*a):return subprocess.check_output(["git","-C",str(self.repo),*a],stderr=subprocess.DEVNULL).decode()
    def commit(self):self.git("add",".");self.git("commit","-qm","synthetic")
    def flat(self,parent=None):
        tree=self.git("rev-parse","HEAD^{tree}").strip()
        commit=self.git("commit-tree",tree,"-p",parent or self.base,"-m","new metadata, same snapshot").strip()
        self.git("reset","--hard",commit);return commit
    def test_exact_source_and_tooling_overlay_accepted(self):
        self.assertEqual(g.source(self.repo,self.anchor)["product_files"],1)
        p=self.repo/"tests/private_settings/image_gate.py";p.write_text("reviewed tooling revision")
        self.commit();flat=self.flat();r=g.source(self.repo,flat)
        self.assertEqual(set(r["tooling_overlay"]),g.GATE_PATHS)
    def test_flat_commit_same_tree_without_anchor_object_accepted(self):
        original_tree=self.git("rev-parse","HEAD^{tree}").strip();flat=self.flat()
        self.assertNotEqual(flat,self.anchor)
        self.assertEqual(self.git("rev-parse","HEAD^{tree}").strip(),original_tree)
        self.assertNotEqual(subprocess.run(["git","-C",str(self.repo),"cat-file","-e",g.ANCHOR],capture_output=True).returncode,0)
        self.assertEqual(g.source(self.repo,flat)["image_commit"],flat)
    def test_unrelated_writer_delta_rejected(self):
        (self.repo/"writer.py").write_text("unexpected");self.commit()
        with self.assertRaisesRegex(g.GateError,"SOURCE_SCOPE_CHANGED"):g.source(self.repo,self.flat())
    def test_product_hash_change_rejected(self):
        (self.repo/"value.txt").write_text("unauthorized product");self.commit()
        with self.assertRaisesRegex(g.GateError,"PRODUCT_HASH_CHANGED"):g.source(self.repo,self.flat())
    def test_product_mode_change_rejected(self):
        self.git("update-index","--chmod=+x","value.txt");self.git("commit","-qm","mode")
        with self.assertRaisesRegex(g.GateError,"PRODUCT_MODE_CHANGED"):g.source(self.repo,self.flat())
    def test_product_path_change_rejected(self):
        self.git("mv","value.txt","renamed.txt");self.git("commit","-qm","rename")
        with self.assertRaisesRegex(g.GateError,"SOURCE_SCOPE_CHANGED"):g.source(self.repo,self.flat())
    def test_deleted_product_rejected(self):
        self.git("rm","value.txt");self.git("commit","-qm","delete")
        with self.assertRaisesRegex(g.GateError,"PRODUCT_PATH_MISSING"):g.source(self.repo,self.flat())
    def test_tooling_mode_change_rejected(self):
        p=sorted(g.GATE_PATHS)[0];self.git("update-index","--chmod=+x",p);self.git("commit","-qm","tool mode")
        with self.assertRaisesRegex(g.GateError,"TOOLING_MODE_CHANGED"):g.source(self.repo,self.flat())
    def test_unapproved_parent_rejected(self):
        self.git("commit","--allow-empty","-qm","not direct base")
        with self.assertRaisesRegex(g.GateError,"BASE_PARENT_CHANGED"):g.source(self.repo,self.git("rev-parse","HEAD").strip())
    def test_wrong_base_tree_rejected(self):
        with patch.object(g,"BASE_TREE","0"*40),self.assertRaisesRegex(g.GateError,"BASE_TREE_CHANGED"):g.source(self.repo,self.anchor)
    def test_wrong_base_rejected(self):
        with patch.object(g,"BASE",self.anchor),self.assertRaisesRegex(g.GateError,"BASE_TREE_CHANGED"):g.source(self.repo,self.anchor)
    def test_candidate_hash_cannot_replace_frozen_blob_identity(self):
        (self.repo/"value.txt").write_text("different");self.commit();flat=self.flat()
        with patch.object(g,"PRODUCT",{"value.txt":g.sha(b"different")}),self.assertRaisesRegex(g.GateError,"PRODUCT_BLOB_CHANGED"):g.source(self.repo,flat)
    def test_default_candidate_resolves_head_not_private_anchor(self):
        out=self.repo/"gate-preflight"
        with patch.object(g.shutil,"which",return_value=None),patch.object(g.signal,"signal"):
            self.assertEqual(g.main(["--repo",str(self.repo),"--out",str(out)]),3)
        data=json.loads((out/"receipt.json").read_text());self.assertEqual(data["candidate"],self.anchor)
        self.assertEqual(data["status"],"BLOCKED_NO_DOCKER");self.assertFalse(data["image_build_pass"])
    def test_invalid_reference_before_git(self):
        with self.assertRaisesRegex(g.GateError,"INVALID_SHA"):g.source(self.repo,"main")
    def test_context_links_traversal_and_size_refused(self):
        for name,kind in [("../escape","file"),("/escape","file"),("app/.env","file"),("app/symlink","link")]:
            stream=io.BytesIO()
            with tarfile.open(fileobj=stream,mode="w")as archive:
                info=tarfile.TarInfo(name)
                if kind=="link":info.type=tarfile.SYMTYPE;info.linkname="/etc/passwd"
                else:info.size=1
                archive.addfile(info,io.BytesIO(b"x")if kind=="file"else None)
            with self.subTest(name=name),tempfile.TemporaryDirectory()as target,patch.object(g.subprocess,"check_output",return_value=stream.getvalue()),self.assertRaises(g.GateError):
                g.materialize(self.repo,self.anchor,Path(target))
    def test_context_regular_files_materialized_without_git(self):
        stream=io.BytesIO()
        with tarfile.open(fileobj=stream,mode="w")as archive:
            info=tarfile.TarInfo("docker/entrypoint.sh");info.size=4;info.mode=0o755;archive.addfile(info,io.BytesIO(b"exit"))
        with tempfile.TemporaryDirectory()as target,patch.object(g.subprocess,"check_output",return_value=stream.getvalue()):
            g.materialize(self.repo,self.anchor,Path(target));p=Path(target)/"docker/entrypoint.sh"
            self.assertEqual(p.read_bytes(),b"exit");self.assertTrue(p.stat().st_mode&0o100)

class ProcessTests(unittest.TestCase):
    def test_bounded_tail_and_failure(self):
        p=g.Process()
        with self.assertRaisesRegex(g.GateError,"COMMAND_FAILED"):
            p.run([sys.executable,"-c","import sys;sys.stdout.write('x'*400000);sys.exit(7)"],5)
        self.assertLessEqual(len(p.last_tail),65536)
    def test_timeout_kills_own_process(self):
        start=time.monotonic();p=g.Process()
        with self.assertRaisesRegex(g.GateError,"COMMAND_TIMEOUT"):
            p.run([sys.executable,"-c","import time;print('started',flush=True);time.sleep(20)"],.2)
        self.assertLess(time.monotonic()-start,4);self.assertIn("started",p.last_tail)
    def test_blocked_stdin_does_not_escape_deadline(self):
        start=time.monotonic()
        with self.assertRaisesRegex(g.GateError,"COMMAND_TIMEOUT"):
            g.Process().run([sys.executable,"-c","import time;time.sleep(20)"],.2,input_data=b"x"*1000000)
        self.assertLess(time.monotonic()-start,4)
    def test_docker_uses_empty_config_and_local_endpoint(self):
        class Transport:
            def run(self,*args):self.args=args;return 0,"ok"
        t=Transport()
        with patch.dict(os.environ,{"DOCKER_HOST":"tcp://unsafe","DOCKER_CONTEXT":"other"}):
            d=g.Docker("/bin/docker","unix:///tmp/owned.sock",t,g.Budget(300),Path("/tmp/empty-fixture-config"))
        d.run("version")
        self.assertEqual(t.args[0][:3],["/bin/docker","--host","unix:///tmp/owned.sock"])
        self.assertNotIn("DOCKER_HOST",t.args[3]);self.assertNotIn("DOCKER_CONTEXT",t.args[3])
        self.assertEqual(t.args[3]["DOCKER_CONFIG"],"/tmp/empty-fixture-config")

class OwnershipTests(unittest.TestCase):
    owner="abcdef012345"
    def setUp(self):self.tmp=tempfile.TemporaryDirectory();self.out=Path(self.tmp.name)
    def tearDown(self):self.tmp.cleanup()
    def test_cross_owner_resource_cannot_be_added(self):
        owned=g.Owned(None,self.owner,self.out)
        with self.assertRaisesRegex(g.GateError,"UNOWNED_NAME"):owned.add("container","someone-elses-db")
    def test_owner_label_mismatch_never_deletes(self):
        class D:
            def __init__(self):self.calls=[]
            def run(self,*args,**kw):self.calls.append(args);return 0,"different-owner"
        d=D();owned=g.Owned(d,self.owner,self.out);name=owned.add("container",f"tf-settings-{self.owner}-app")
        result=owned.cleanup();self.assertFalse(result["all_owned_absent"])
        self.assertFalse(any("rm"in a for a in d.calls))
    def test_partial_creation_cleanup_only_owned(self):
        class D:
            def __init__(self):self.calls=[];self.deleted=False
            def run(self,*args,**kw):
                self.calls.append(args)
                if "rm"in args:self.deleted=True;return 0,"removed"
                return (1,"Error: No such object")if self.deleted else(0,"abcdef012345")
        d=D();o=g.Owned(d,self.owner,self.out);o.add("container",f"tf-settings-{self.owner}-app")
        self.assertTrue(o.cleanup()["all_owned_absent"]);self.assertTrue(d.deleted)
        self.assertFalse(any("prune"in a for a in d.calls))
    def test_daemon_failure_not_reported_clean(self):
        class D:
            def run(self,*args,**kw):return 1,"daemon unavailable"
        o=g.Owned(D(),self.owner,self.out);o.add("image",f"tf-settings-{self.owner}-candidate")
        self.assertFalse(o.cleanup()["all_owned_absent"])
    def test_cleanup_stops_at_global_deadline(self):
        times=iter([0,91]);o=g.Owned(None,self.owner,self.out,lambda:next(times))
        o.add("network",f"tf-settings-{self.owner}-net")
        self.assertFalse(o.cleanup()["all_owned_absent"])
    def test_no_docker_preflight_does_not_execute(self):
        with tempfile.TemporaryDirectory()as t,patch.object(g,"source",return_value={"exact":True}),patch.object(g.shutil,"which",return_value=None),patch.object(g,"execute")as execute,patch.object(g.signal,"signal"):
            out=Path(t)/"receipt";self.assertEqual(g.main(["--repo",t,"--candidate",g.ANCHOR,"--out",str(out)]),3)
            r=json.loads((out/"receipt.json").read_text())
            self.assertEqual(r["status"],"BLOCKED_NO_DOCKER");self.assertFalse(r["image_rollback_pass"]);execute.assert_not_called()

class WorkflowTests(unittest.TestCase):
    """Only changed manual routing is replayed. No former30-case suite."""
    branch="refs/heads/codex/teraflow-settings-image-network-20261212"
    @classmethod
    def setUpClass(cls):
        import yaml
        cls.root=Path(__file__).resolve().parents[2]
        cls.base=yaml.load(subprocess.check_output(["git","-C",str(cls.root),"show",g.BASE+":.github/workflows/uji.yml"]),Loader=yaml.BaseLoader)
        cls.current=yaml.load((cls.root/".github/workflows/uji.yml").read_text(),Loader=yaml.BaseLoader)
    def enabled(self,expression,scope="",ref=None,event="workflow_dispatch",attempt="1"):
        import ast
        ref=ref or self.branch
        values={"github.event_name":event,"github.ref":ref,"github.run_attempt":attempt,"inputs.cakupan":scope}
        text=expression[3:-2].strip()
        for key,value in values.items():text=text.replace(key,json.dumps(value))
        tree=ast.parse(text.replace("&&"," and ").replace("||"," or "),mode="eval")
        allowed=(ast.Expression,ast.BoolOp,ast.Compare,ast.Constant,ast.And,ast.Or,ast.Eq,ast.NotEq)
        self.assertTrue(all(isinstance(n,allowed)for n in ast.walk(tree)))
        return bool(eval(compile(tree,"<routing-model>","eval"),{"__builtins__":{}},{}))
    def selected(self,scope="",**kw):
        return [name for name,j in self.current["jobs"].items()if self.enabled(j["if"],scope,**kw)]
    def test_registered_path_and_only_new_choice(self):
        a=copy.deepcopy(self.current["on"]);b=copy.deepcopy(self.base["on"])
        self.assertEqual(set(a),{"push","workflow_dispatch"})
        self.assertEqual(a["push"],b["push"])
        options=a["workflow_dispatch"]["inputs"]["cakupan"]["options"]
        self.assertEqual(options.pop(),"pengaturan-image");self.assertEqual(a,b)
        self.assertFalse((self.root/".github/workflows/uji-pengaturan-image.yml").exists())
    def test_exact_manual_ref_runs_only_settings_and_rerun_is_off(self):
        self.assertEqual(self.selected("pengaturan-image"),["pengaturan-image"])
        for changes in [{"attempt":"2"},{"event":"push"},{"event":"pull_request"},{"ref":"refs/heads/main"},{"ref":"refs/heads/other"}]:
            with self.subTest(changes=changes):self.assertEqual(self.selected("pengaturan-image",**changes),[])
    def test_old_scopes_and_default_cannot_run_on_settings_branch(self):
        scopes=self.base["on"]["workflow_dispatch"]["inputs"]["cakupan"]["options"]
        for event in ["workflow_dispatch","push","pull_request"]:
            for scope in ["",*scopes,"invalid"]:
                with self.subTest(event=event,scope=scope):self.assertEqual(self.selected(scope,event=event),[])
    def test_other_refs_old_jobs_unchanged(self):
        for name,before in self.base["jobs"].items():
            after=copy.deepcopy(self.current["jobs"][name]);a=after.pop("if");b=copy.deepcopy(before);original=b.pop("if")
            self.assertEqual(after,b)
            for ref in ["refs/heads/main","refs/heads/codex/teraflow-history-controls-release-20261211","refs/heads/codex/teraflow-canonical-shell-20261212"]:
                for event in ["workflow_dispatch","push"]:
                    for scope in self.base["on"]["workflow_dispatch"]["inputs"]["cakupan"]["options"]:
                        self.assertEqual(self.enabled(a,scope,ref=ref,event=event),self.enabled(original,scope,ref=ref,event=event))
    def test_consumed_ref_inert_in_new_workflow_definition(self):
        ref="refs/heads/codex/teraflow-settings-image-gate-20261212"
        for event in("workflow_dispatch","push","pull_request"):
            for scope in("", "pengaturan-image",*self.base["on"]["workflow_dispatch"]["inputs"]["cakupan"]["options"]):
                self.assertEqual(self.selected(scope,ref=ref,event=event),[])
    def test_one_job_minimal_permissions_and_bounded_artifacts(self):
        self.assertEqual(set(self.current["jobs"])-set(self.base["jobs"]),{"pengaturan-image"})
        job=self.current["jobs"]["pengaturan-image"]
        self.assertEqual(job["permissions"],{"contents":"read"});self.assertEqual(job["timeout-minutes"],"50")
        self.assertNotIn("matrix",job);self.assertNotIn("services",job);self.assertNotIn("needs",job)
        self.assertEqual(job["concurrency"]["cancel-in-progress"],"false")
        text=json.dumps(job)
        for forbidden in ["secrets.","penggilingan-beras","pytest","npm test","cargo test","git push","railway ","prune","workflow_dispatches"]:
            self.assertNotIn(forbidden,text)
        self.assertEqual(sum("--execute"in s.get("run","")for s in job["steps"]),1)
        self.assertEqual(sum("--cleanup-only"in s.get("run","")for s in job["steps"]),1)
        self.assertEqual(job["steps"][0]["with"]["persist-credentials"],"false")
        self.assertEqual(job["steps"][-1]["with"]["retention-days"],"1")
        unit=next(s["run"]for s in job["steps"]if s.get("name")=="Check changed manual workflow routing only")
        self.assertEqual(unit,"python tests/private_settings/test_image_gate.py WorkflowTests ArtifactTests -v")
        stage=job["steps"][-2];upload=job["steps"][-1]
        self.assertEqual(stage["id"],"artifact_gate");self.assertIn("--prepare-artifacts",stage["run"])
        self.assertIn("steps.artifact_gate.outcome == 'success'",upload["if"])
        self.assertEqual(upload["with"]["path"].splitlines(),["$"+"{{ runner.temp }}/settings-image-gate/artifacts/receipt.json","$"+"{{ runner.temp }}/settings-image-gate/artifacts/cleanup-receipt.json"])
        self.assertEqual(upload["with"]["compression-level"],"9")
    def test_allowed_overlay_is_existing_workflow_not_new_discovery_file(self):
        self.assertEqual(g.GATE_PATHS,{".github/workflows/uji.yml","tests/private_settings/image_gate.py","tests/private_settings/image_fixture.py","tests/private_settings/test_image_gate.py"})

class ArtifactTests(unittest.TestCase):
    def test_only_two_receipts_stage_at_max_and_zip_below_one_mib(self):
        import zipfile
        with tempfile.TemporaryDirectory()as t:
            out=Path(t)
            for name,key in [("receipt.json","status"),("cleanup-receipt.json","failed")]:
                data={key:""};empty=json.dumps(data).encode()
                data[key]=os.urandom(65536).hex()[:g.ARTIFACT_PER_FILE-len(empty)]
                raw=json.dumps(data).encode();self.assertEqual(len(raw),g.ARTIFACT_PER_FILE)
                (out/name).write_bytes(raw)
            (out/"diagnostic-tail.log").write_text("PRIVATE DEBUG MUST NOT UPLOAD")
            result=g.prepare_artifacts(out)
            self.assertEqual(result["uncompressed_bytes"],262144)
            self.assertEqual(sorted(p.name for p in(out/"artifacts").iterdir()),["cleanup-receipt.json","receipt.json"])
            with zipfile.ZipFile(out/"aggregate.zip","w",compression=zipfile.ZIP_DEFLATED)as z:
                for p in(out/"artifacts").iterdir():z.write(p,p.name)
            self.assertLess((out/"aggregate.zip").stat().st_size,1048576)
    def test_bad_contents_rejected_before_staging(self):
        for content,code in [
            (b"x"*(g.ARTIFACT_PER_FILE+1),"ARTIFACT_FILE_LIMIT"),
            (b"not-json","ARTIFACT_INVALID_JSON"),
            (b'{"password":"unexpected"}',"ARTIFACT_UNKNOWN_FIELDS"),
            (b'{"failure_code":"postgresql://fake:fixture@host/db"}',"ARTIFACT_SENSITIVE_VALUE"),
        ]:
            with self.subTest(code=code),tempfile.TemporaryDirectory()as t:
                out=Path(t);(out/"receipt.json").write_bytes(content)
                with self.assertRaisesRegex(g.GateError,code):g.prepare_artifacts(out)
                self.assertFalse((out/"artifacts").exists())
    def test_links_and_missing_receipt_refused(self):
        with tempfile.TemporaryDirectory()as t:
            out=Path(t)
            with self.assertRaisesRegex(g.GateError,"ARTIFACT_RECEIPT_MISSING"):g.prepare_artifacts(out)
            real=out/"synthetic.json";real.write_text('{"status":"NOT_RUN"}')
            (out/"receipt.json").symlink_to(real)
            with self.assertRaisesRegex(g.GateError,"ARTIFACT_LINK_REFUSED"):g.prepare_artifacts(out)
            self.assertFalse((out/"artifacts").exists())
    def test_stage_cannot_be_reused(self):
        with tempfile.TemporaryDirectory()as t:
            out=Path(t);(out/"receipt.json").write_text('{"status":"NOT_RUN"}')
            g.prepare_artifacts(out)
            with self.assertRaisesRegex(g.GateError,"ARTIFACT_STAGE_EXISTS"):g.prepare_artifacts(out)
    def test_prepare_cannot_be_combined_with_execute(self):
        with tempfile.TemporaryDirectory()as t,patch.object(g,"execute")as execute,patch.object(g.signal,"signal"):
            out=Path(t)/"not-created"
            with self.assertRaisesRegex(g.GateError,"CONFLICTING_MODES"):
                g.main(["--repo",t,"--out",str(out),"--execute","--prepare-artifacts"])
            execute.assert_not_called();self.assertFalse(out.exists())

class DeltaTraceTests(unittest.TestCase):
    def test_resolved_digest_survives_large_build_log(self):
        p=g.Process()
        image="docker.io/library/python:3.11-slim@sha256:"+"a"*64
        program="import sys;print("+repr(image)+",flush=True);sys.stdout.write('x'*400000)"
        p.run([sys.executable,"-c",program],5)
        self.assertIn(image,p.resolved_from);self.assertLessEqual(len(p.last_tail),65536)
    def test_interrupted_command_terminates_child_before_cleanup(self):
        original=g.subprocess.Popen;children=[]
        def start(*a,**kw):
            p=original(*a,**kw);wait=p.wait;first=[True]
            def interrupted_wait(*args,**kwargs):
                if first[0]:
                    first[0]=False;raise g.GateError("INTERRUPTED")
                return wait(*args,**kwargs)
            p.wait=interrupted_wait;children.append(p);return p
        with patch.object(g.subprocess,"Popen",side_effect=start):
            with self.assertRaisesRegex(g.GateError,"INTERRUPTED"):
                g.Process().run([sys.executable,"-c","import time;time.sleep(20)"],5)
        self.assertIsNotNone(children[0].poll())
    def test_malformed_cleanup_ledger_never_mutates_docker(self):
        with tempfile.TemporaryDirectory()as t:
            out=Path(t);(out/"owned.json").write_text(json.dumps({"owner":"abcdef012345","resources":[["container","other-owner-app"]]}))
            with patch.object(g.shutil,"which",return_value="/bin/docker"),patch.object(g,"daemon",return_value="unix:///tmp/fixture"),patch.object(g.Docker,"run")as run:
                with self.assertRaisesRegex(g.GateError,"UNOWNED_NAME"):g.cleanup_only(out)
                run.assert_not_called()

class DiagnosticDeltaTests(unittest.TestCase):
    def test_original_command_tail_and_exit_survive_cleanup(self):
        p=g.Process()
        program="import sys;print('sqlalchemy.exc.IntegrityError: synthetic-original');sys.exit(7)"
        with self.assertRaises(g.GateError)as cm:p.run([sys.executable,"-c",program],5)
        error=cm.exception
        p.run([sys.executable,"-c","print('cleanup-success')"],5)
        self.assertEqual(error.exit_code,7)
        self.assertIn("synthetic-original",error.diagnostic_tail)
        self.assertIn("synthetic-original",p.first_failure_tail)
        self.assertNotIn("synthetic-original",p.last_tail)
        self.assertEqual(g.failure_summary(error,"database_c1_seed"),{"stage":"database_c1_seed","code":"COMMAND_FAILED","exit_code":7,"exception_classes":["IntegrityError"]})
    def test_public_summary_excludes_raw_secret_and_stage_path(self):
        e=g.GateError("COMMAND_FAILED",exit_code=1,diagnostic_tail="asyncpg.exceptions.InvalidCatalogNameError: postgresql://fake:synthetic-secret@fixture-pg/db\nSQL parameters synthetic-secret")
        summary=g.failure_summary(e,"database_c1_seed")
        text=json.dumps(summary);self.assertNotIn("synthetic-secret",text);self.assertNotIn("postgresql://",text);self.assertNotIn("SQL",text)
        self.assertEqual(summary["exception_classes"],["InvalidCatalogNameError"])
        with self.assertRaisesRegex(g.GateError,"UNSAFE_FAILURE_STAGE"):g.failure_summary(e,"/unexpected/private/path")
    def test_docker_wrapper_freezes_timeout_tail(self):
        class Transport:
            last_tail="original timeout context"
            first_failure_tail=""
            def run(self,*a):raise g.GateError("COMMAND_TIMEOUT")
        p=Transport();d=g.Docker("/bin/docker","unix:///tmp/synthetic.sock",p,g.Budget(300),Path("/tmp/no-auth"))
        with self.assertRaises(g.GateError)as cm:d.run("version")
        p.last_tail="cleanup overwritten"
        self.assertEqual(cm.exception.diagnostic_tail,"original timeout context")
        self.assertEqual(p.first_failure_tail,"original timeout context")
    def test_seed_failure_stage_preserved_before_owned_cleanup(self):
        class D:
            def __init__(self,*a):self.process=a[2]
            def run(self,*args,**kw):
                if args[0]=="build":
                    self.process.resolved_from={f"docker.io/library/{x}:synthetic@sha256:"+("a"*64)for x in("node","rust","python")}
                if args[:2]==("image","inspect"):return 0,"sha256:"+"b"*64
                if args[0]=="run"and args[-1]=="seed":
                    raise g.GateError("COMMAND_FAILED",exit_code=9,diagnostic_tail="sqlalchemy.exc.IntegrityError: synthetic failure")
                return 0,"synthetic"
        class Owner:
            def __init__(self,*a):self.process=a[0].process
            def add(self,kind,name):return name
            def remove(self,*a):self.process.last_tail="cleanup command"
            def cleanup(self):
                self.process.last_tail="all cleaned"
                return {"all_owned_absent":True,"failed":[],"global_prune_used":False}
        with tempfile.TemporaryDirectory()as t,patch.object(g,"Docker",D),patch.object(g,"Owned",Owner),patch.object(g,"materialize"):
            receipt={"images":{},"cycles":[]}
            with self.assertRaisesRegex(g.GateError,"COMMAND_FAILED"):
                g.execute(Path(t),g.BASE,Path(t),g.Budget(300),receipt,g.Process(),g.Redactor(),"/bin/docker","unix:///tmp/synthetic.sock")
            self.assertEqual(receipt["failure_detail"]["stage"],"database_c1_seed")
            self.assertEqual(receipt["failure_detail"]["exit_code"],9)
            self.assertEqual(receipt["failure_detail"]["exception_classes"],["IntegrityError"])
            self.assertTrue(receipt["cleanup"]["all_owned_absent"])
            self.assertEqual(receipt["cycles"],[])
    def test_new_metadata_receipt_still_uses_bounded_allowlist(self):
        with tempfile.TemporaryDirectory()as t:
            out=Path(t);data={"status":"FAILED","stage":"database_c1_seed","failure_detail":{"stage":"database_c1_seed","code":"COMMAND_FAILED","exit_code":1,"exception_classes":["IntegrityError"]}}
            (out/"receipt.json").write_text(json.dumps(data))
            (out/"diagnostic-tail.log").write_text("synthetic private debug")
            result=g.prepare_artifacts(out)
            self.assertEqual(result["files"],["receipt.json"])
            self.assertLessEqual(result["uncompressed_bytes"],262144)
            self.assertFalse((out/"artifacts"/"diagnostic-tail.log").exists())

class RunnerIsolationDeltaTests(unittest.TestCase):
    def inject(self,target=None,secondary_cleanup_failure=False,logical_http_failure=False,calls=None,unpublished_ports=False):
        receipt={"images":{},"cycles":[]}
        class D:
            def __init__(self,*a):self.process=a[2]
            def run(self,*args,**kw):
                if calls is not None:calls.append(args)
                if unpublished_ports and args[0]=="port":raise g.GateError("COMMAND_FAILED",exit_code=1,diagnostic_tail="no public port published")
                if receipt.get("stage")==target:
                    raise g.GateError("COMMAND_FAILED",exit_code=73,diagnostic_tail="SyntheticPrimaryError: first failure")
                if args[0]=="build":
                    self.process.resolved_from={f"docker.io/library/{x}:synthetic@sha256:"+("a"*64)for x in("node","rust","python")}
                if args[:2]==("image","inspect"):return 0,"sha256:"+"b"*64
                if args[0]=="port":return 0,"127.0.0.1:12345"
                if args[0]=="exec"and args[-1]=="assets":return 0,"[]"
                return 0,"synthetic"
        class Owner:
            def __init__(self,*a):self.process=a[0].process
            def add(self,kind,name):return name
            def remove(self,kind,name):
                self.process.last_tail="secondary cleanup output"
                if secondary_cleanup_failure and (
                    target=="database_c1_seed"and name.endswith("-seed-c1")
                    or logical_http_failure and name.endswith("-c1-warm")
                    or target=="c1_warm_snapshot"and name.endswith("-c1-warm")
                ):
                    raise g.GateError("COMMAND_FAILED",exit_code=81,diagnostic_tail="SyntheticCleanupError: later failure")
            def cleanup(self):return {"all_owned_absent":True,"failed":[],"global_prune_used":False}
        class Client:
            def __init__(self,*a):pass
            def request(self,path,**kw):
                if path=="/health":return 200,{},json.dumps({"status":"ok","company_id":1,"build":{"commit":g.BASE},"skema":{"revisi":g.SCHEMA,"selaras":True}}).encode()
                if path=="/timbangan/api/v1/pengaturan/katalog":return 404,{},b""
                return 200,{},b"native"
            def login(self,*a):
                if logical_http_failure:raise g.GateError("REAL_LOGIN_FAILED")
            def cookie(self):return "synthetic"
        with tempfile.TemporaryDirectory()as t,patch.object(g,"Docker",D),patch.object(g,"Owned",Owner),patch.object(g,"Client",Client),patch.object(g,"internal_app_origin",return_value="http://127.0.0.1:12345",create=True),patch.object(g,"materialize"),patch.object(g,"matches_assets"):
            with self.assertRaises(g.GateError):
                g.execute(Path(t),g.BASE,Path(t),g.Budget(300),receipt,g.Process(),g.Redactor(),"/bin/docker","unix:///tmp/synthetic.sock")
        return receipt
    def test_postbuild_command_stage_matrix(self):
        for stage in ["network_create","postgres_start","database_c1_create","database_c1_seed","c1_warm_snapshot"]:
            with self.subTest(stage=stage):
                receipt=self.inject(stage)
                self.assertEqual(receipt["failure_detail"],{"stage":stage,"code":"COMMAND_FAILED","exit_code":73,"exception_classes":["SyntheticPrimaryError"]})
                self.assertEqual(receipt["cycles"],[])
                self.assertTrue(receipt["cleanup"]["all_owned_absent"])
    def test_seed_primary_survives_failing_cleanup(self):
        receipt=self.inject("database_c1_seed",secondary_cleanup_failure=True)
        self.assertEqual(receipt["failure_detail"]["stage"],"database_c1_seed")
        self.assertEqual(receipt["failure_detail"]["exit_code"],73)
        self.assertEqual(receipt["failure_detail"]["exception_classes"],["SyntheticPrimaryError"])
    def test_logical_http_primary_survives_failing_cleanup(self):
        receipt=self.inject(secondary_cleanup_failure=True,logical_http_failure=True)
        self.assertEqual(receipt["failure_detail"],{"stage":"c1_warm_http","code":"REAL_LOGIN_FAILED","exit_code":None,"exception_classes":[]})
    def test_snapshot_primary_survives_failing_cleanup(self):
        receipt=self.inject("c1_warm_snapshot",secondary_cleanup_failure=True)
        self.assertEqual(receipt["failure_detail"]["stage"],"c1_warm_snapshot")
        self.assertEqual(receipt["failure_detail"]["exit_code"],73)
        self.assertEqual(receipt["failure_detail"]["exception_classes"],["SyntheticPrimaryError"])

class SafeFailureHintsDeltaTests(unittest.TestCase):
    def test_fixed_category_never_exports_raw_message(self):
        error=g.GateError("COMMAND_FAILED",exit_code=125,diagnostic_tail="Error: no space left on device; synthetic-private-secret")
        summary=g.failure_summary(error,"postgres_start")
        self.assertEqual(summary["reason_category"],"storage_full")
        self.assertNotIn("synthetic-private-secret",json.dumps(summary))
        unknown=g.failure_summary(g.GateError("COMMAND_FAILED",diagnostic_tail="unknown synthetic message"),"postgres_start")
        self.assertNotIn("reason_category",unknown)
    def test_only_public_or_fixture_source_frames_allowed(self):
        tail='File "/sensitive/location/private.py", line 19, in hidden\nFile "/app/app/timbangan/models.py", line 7, in validate\nFile "<stdin>", line 41, in seed\nFile "/app/app/../secrets.py", line 1, in hidden\nsqlalchemy.exc.IntegrityError: violates not-null constraint with synthetic-private-secret'
        summary=g.failure_summary(g.GateError("COMMAND_FAILED",diagnostic_tail=tail),"database_c1_seed")
        self.assertEqual(summary["source_frames"],[{"path":"app/timbangan/models.py","line":7,"function":"validate"},{"path":"<fixture-stdin>","line":41,"function":"seed"}])
        self.assertEqual(summary["reason_category"],"database_constraint_failed")
        self.assertNotIn("synthetic-private-secret",json.dumps(summary))
        self.assertNotIn("/sensitive/",json.dumps(summary))


class InternalEndpointDeltaTests(unittest.TestCase):
    owner="abcdef012345";network="tf-settings-abcdef012345-net";name="tf-settings-abcdef012345-c1-warm"
    def fixture(self):
        info={"Name":self.network,"Id":"synthetic-network","Driver":"bridge","Internal":True,"Labels":{"hmu.fixture.owner":self.owner},"Options":{},"IPAM":{"Config":[{"Subnet":"172.30.0.0/24"}]}}
        endpoints={self.network:{"NetworkID":info["Id"],"IPAddress":"172.30.0.9"}}
        labels={"hmu.fixture.owner":self.owner}
        return info,endpoints,labels
    def origin(self,info=None,endpoints=None,labels=None,tracked=True):
        i,e,l=self.fixture();i=i if info is None else info;e=e if endpoints is None else endpoints;l=l if labels is None else labels
        class D:
            def run(self,*a,**kw):
                if a[:2]==("network","inspect"):return 0,json.dumps([i])
                return 0,json.dumps(l if a[-1]=='{{json .Config.Labels}}'else e)
        class O:pass
        o=O();o.owner=self.owner;o.resources=[("network",self.network),("container",self.name)]if tracked else []
        return g.internal_app_origin(D(),o,self.name,self.network)
    def test_owned_internal_origin_preserves_clients_without_host_publication(self):
        origin=self.origin();self.assertEqual(origin,"http://172.30.0.9:8080")
        self.assertIs(g.clean_origin(origin),origin)
        info,_,_=self.fixture();info["Options"]=None
        self.assertEqual(self.origin(info=info),origin)
        self.assertEqual(g.Client(origin,g.Redactor()).origin,origin)
        with self.assertRaises(g.GateError):g.clean_origin(str(origin))
        with self.assertRaises(g.GateError):g.FixtureOrigin(str(origin),object())
    def test_network_owner_driver_internal_mode_and_tracking_fail_closed(self):
        info,_,_=self.fixture()
        for changes in [{"Internal":False},{"Driver":"host"},{"Labels":{"hmu.fixture.owner":"other"}},{"Options":{"com.docker.network.bridge.gateway_mode_ipv4":"isolated"}}]:
            with self.subTest(changes=changes),self.assertRaises(g.GateError):self.origin(info={**info,**changes})
        with self.assertRaises(g.GateError):self.origin(tracked=False)
    def test_container_scope_network_identity_and_ip_fail_closed(self):
        _,e,_=self.fixture()
        with self.assertRaises(g.GateError):self.origin(labels={"hmu.fixture.owner":"other"})
        with self.assertRaises(g.GateError):self.origin(endpoints={**e,"outside":{}})
        for key,value in[("NetworkID","wrong"),("IPAddress","8.8.8.8"),("IPAddress","172.31.0.9"),("IPAddress","172.30.0.0"),("IPAddress","172.30.0.255"),("IPAddress","::1")]:
            with self.subTest(key=key,value=value),self.assertRaises(g.GateError):self.origin(endpoints={self.network:{**e[self.network],key:value}})
    def test_docker_command_identity_redacted_on_failure(self):
        class P:
            last_tail="synthetic-private-details";first_failure_tail=""
            def run(self,*a):raise g.GateError("COMMAND_FAILED",exit_code=1)
        d=g.Docker("/bin/docker","unix:///tmp/synthetic.sock",P(),g.Budget(300),Path("/tmp/unused"))
        with self.assertRaises(g.GateError)as cm:d.run("inspect","synthetic-private-name")
        s=g.failure_summary(cm.exception,"c1_warm_endpoint")
        self.assertEqual(s["command_kind"],"docker_inspect");self.assertNotIn("synthetic-private",json.dumps(s))
    def test_cycle_keeps_internal_network_and_no_port_publication(self):
        calls=[]
        receipt=RunnerIsolationDeltaTests().inject("c1_warm_snapshot",calls=calls,unpublished_ports=True)
        self.assertEqual(receipt["failure_detail"]["stage"],"c1_warm_snapshot")
        self.assertEqual(receipt["failure_detail"]["exit_code"],73)
        self.assertTrue(any(a[:3]==("network","create","--internal")for a in calls))
        self.assertFalse(any(a[0]=="port"or"--publish"in a for a in calls))
        apps=[a for a in calls if a[0]=="run"and"--detach"in a and"--memory"in a and a[a.index("--memory")+1]=="1024m"]
        self.assertEqual(len(apps),1)
        self.assertIn("--network",apps[0]);self.assertEqual(apps[0][apps[0].index("--cpus")+1],"2")
    def test_endpoint_delta_reaches_snapshot_and_keeps_primary_error(self):
        # Only the endpoint boundary is mocked; reuse the runner's prior model.
        receipt=RunnerIsolationDeltaTests().inject("c1_warm_snapshot",secondary_cleanup_failure=True)
        self.assertEqual(receipt["failure_detail"]["stage"],"c1_warm_snapshot")
        self.assertEqual(receipt["failure_detail"]["exit_code"],73)
        self.assertTrue(receipt["cleanup"]["all_owned_absent"])


class NetworkPreflightDeltaTests(unittest.TestCase):
    def test_first_error_has_distinct_endpoint_probe_stage_and_no_raw_tail(self):
        fixture=InternalEndpointDeltaTests();info,endpoints,labels=fixture.fixture()
        class O:pass
        o=O();o.owner=fixture.owner;o.resources=[("container",fixture.name),("network",fixture.network)]
        for fail,suffix in[(0,"network"),(1,"owner"),(2,"address")]:
            receipt={"stage":"c1_warm_endpoint"}
            class D:
                count=0
                def run(self,*a,**kw):
                    index=self.count;self.count+=1
                    if index==fail:raise g.GateError("COMMAND_FAILED",exit_code=23,diagnostic_tail="synthetic raw private output")
                    return 0,json.dumps([info]if index==0 else labels if index==1 else endpoints)
            with self.subTest(fail=fail),self.assertRaises(g.GateError)as cm:g.internal_app_origin(D(),o,fixture.name,fixture.network,receipt)
            summary=g.failure_summary(cm.exception,receipt["stage"])
            self.assertEqual(summary["stage"],"c1_warm_endpoint_"+suffix);self.assertEqual(summary["exit_code"],23)
            self.assertNotIn("synthetic raw",json.dumps(summary))
    def test_rootful_local_linux_daemon_only_with_safe_probe_stages(self):
        class P:
            def __init__(self,security=None,target=None):self.security=["name=seccomp,profile=builtin"]if security is None else security;self.target=target;self.calls=[]
            def run(self,args,*a):
                self.calls.append(args)
                if self.target and self.target in args:raise g.GateError("COMMAND_FAILED",exit_code=24,diagnostic_tail="private probe output")
                return 0,"unix:///tmp/synthetic.sock"if"context"in args else"linux/amd64"if"version"in args else json.dumps(self.security)
        with patch.dict(os.environ,{},clear=True),patch.object(g.sys,"platform","linux"):
            receipt={};p=P();self.assertEqual(g.daemon("/bin/docker",p,receipt),"unix:///tmp/synthetic.sock");self.assertEqual(receipt["stage"],"docker_security")
            for options in[["name=rootless"],["name=ROOTLESS"],{}]:
                with self.subTest(options=options),self.assertRaises(g.GateError):g.daemon("/bin/docker",P(options),{})
            for target,stage in[("context","docker_context"),("version","docker_version"),("info","docker_security")]:
                receipt={}
                with self.subTest(target=target),self.assertRaises(g.GateError)as cm:g.daemon("/bin/docker",P(target=target),receipt)
                self.assertEqual(g.failure_summary(cm.exception,receipt["stage"])["stage"],stage)
        with patch.object(g.sys,"platform","darwin"),self.assertRaisesRegex(g.GateError,"NON_LINUX_DOCKER_HOST"):g.daemon("/bin/docker",P(),{})
    def test_routed_unprotected_or_unknown_bridge_modes_refused(self):
        fixture=InternalEndpointDeltaTests();info,_,_=fixture.fixture()
        for mode in["routed","nat-unprotected","isolated","unknown"]:
            with self.subTest(mode=mode),self.assertRaisesRegex(g.GateError,"FIXTURE_BRIDGE_MODE"):fixture.origin(info={**info,"Options":{"com.docker.network.bridge.gateway_mode_ipv4":mode}})
    def test_new_ref_only_one_manual_job_no_old_ref_or_automatic_event(self):
        WorkflowTests.setUpClass();w=WorkflowTests()
        self.assertEqual(w.selected("pengaturan-image"),["pengaturan-image"])
        refs=[WorkflowTests.branch,"refs/heads/codex/teraflow-settings-image-diagnosis-20261212","refs/heads/codex/teraflow-settings-image-gate-20261212"]
        for ref in refs:
            for event in["push","pull_request"]:
                self.assertEqual(w.selected("pengaturan-image",ref=ref,event=event),[])
            for scope in["",*w.base["on"]["workflow_dispatch"]["inputs"]["cakupan"]["options"]]:
                self.assertEqual(w.selected(scope,ref=ref),[])
        for ref in refs[1:]:self.assertEqual(w.selected("pengaturan-image",ref=ref),[])
        self.assertEqual(w.selected("pengaturan-image",attempt="2"),[])
        self.assertEqual(w.current["on"]["push"],w.base["on"]["push"])


class CleanupOnlyEntryRegression(unittest.TestCase):
    def test_cleanup_only_cli_owned_inventory_and_second_check(self):
        import contextlib
        owner="abcdef012345"
        resources=[("network",f"tf-settings-{owner}-net"),("image",f"tf-settings-{owner}-image"),("container",f"tf-settings-{owner}-app")]
        alive={name:True for _,name in resources};calls=[];removed=[]
        class Transport:
            last_tail="";first_failure_tail=""
            def run(self,args,timeout,input_data=None,env=None,check=True):
                if args[1:3]==["context","inspect"]:return 0,"unix:///tmp/synthetic.sock"
                self.last_tail=""
                assert args[1:3]==["--host","unix:///tmp/synthetic.sock"]
                command=args[3:]
                if command[0]=="version":return 0,"linux/amd64"
                if command[0]=="info":return 0,json.dumps(["name=seccomp,profile=builtin"])
                assert json.loads((Path(env["DOCKER_CONFIG"])/"config.json").read_text())=={"auths":{}}
                calls.append(command)
                kind,action=command[:2];assert kind in("network","image","container")
                name=command[2]if action=="inspect"else command[-1]
                assert(kind,name)in resources
                if action=="inspect":
                    if alive[name]:return 0,owner
                    return 1,"Error: No such object"
                assert action=="rm"and alive[name]
                alive[name]=False;removed.append(name);return 0,"removed"
        with tempfile.TemporaryDirectory()as tmp:
            out=Path(tmp);(out/"owned.json").write_text(json.dumps({"owner":owner,"resources":resources}))
            primary='{"status":"PASS","production":false}\n';(out/"receipt.json").write_text(primary)
            with patch.object(g,"Process",Transport),patch.object(g.shutil,"which",return_value="/bin/docker"),patch.object(g.signal,"signal"),patch.object(g,"execute")as execute,patch.object(g,"source")as source,patch.object(g.sys,"platform","linux"),patch.dict(os.environ,{},clear=True):
                for attempt in range(2):
                    with contextlib.redirect_stdout(io.StringIO()):
                        status=g.main(["--repo",str(out),"--out",str(out),"--cleanup-only"])
                    self.assertEqual(status,0)
                    answer=json.loads((out/"cleanup-receipt.json").read_text())
                    self.assertEqual(answer,{"all_owned_absent":True,"failed":[],"global_prune_used":False})
                    self.assertEqual((out/"receipt.json").read_text(),primary)
                execute.assert_not_called();source.assert_not_called()
            self.assertEqual(len(removed),3);self.assertEqual(removed,[name for _,name in reversed(resources)])
            self.assertTrue(all(not alive[name]for _,name in resources))
            self.assertFalse(any("prune"in x for x in calls))
            staged=g.prepare_artifacts(out)
            self.assertEqual(staged["files"],["cleanup-receipt.json","receipt.json"])
            self.assertNotIn("abcdef012345",(out/"artifacts/cleanup-receipt.json").read_text())
        self.assertFalse(Path(tmp).exists())


class CleanupWorkflowTests(unittest.TestCase):
    def test_only_cleanup_job_on_cleanup_ref_and_no_application_rebuild(self):
        import yaml
        root=Path(__file__).resolve().parents[2]
        WorkflowTests.setUpClass();w=WorkflowTests()
        ref="refs/heads/codex/teraflow-settings-cleanup-check-20261212"
        self.assertEqual(w.selected("pengaturan-cleanup",ref=ref),["pengaturan-cleanup"])
        for event in("push","pull_request"):
            self.assertEqual(w.selected("pengaturan-cleanup",ref=ref,event=event),[])
        for scope in("",*w.base["on"]["workflow_dispatch"]["inputs"]["cakupan"]["options"],"pengaturan-image"):
            self.assertEqual(w.selected(scope,ref=ref),[])
        self.assertEqual(w.selected("pengaturan-cleanup",ref=ref,attempt="2"),[])
        self.assertEqual(w.selected("pengaturan-cleanup",ref="refs/heads/main"),[])
        prior=copy.deepcopy(w.base)
        self.assertEqual(w.current["on"]["push"],prior["on"]["push"])
        for name,previous in prior["jobs"].items():
            now=copy.deepcopy(w.current["jobs"][name]);now.pop("if");before=copy.deepcopy(previous);before.pop("if");self.assertEqual(now,before)
        job=w.current["jobs"]["pengaturan-cleanup"]
        self.assertEqual(job["timeout-minutes"],"10");self.assertEqual(job["permissions"],{"contents":"read"})
        raw=json.dumps(job)
        for forbidden in("playwright","cargo ","npm ","docker push","railway ","pytest","--execute","DATABASE_URL",chr(36)+"{{ secrets."):
            self.assertNotIn(forbidden,raw)
        self.assertIn("FROM scratch",raw);self.assertIn("--cleanup-only",raw)
        probe=job["steps"][4]["run"];self.assertNotIn('"prune"',probe)
        import ast
        lines=probe.splitlines();self.assertEqual(lines[0],"python - <<'PY'");self.assertEqual(lines[-1],"PY")
        ast.parse("\n".join(lines[1:-1]))
        self.assertEqual(job["steps"][-1]["with"]["retention-days"],"1")
        self.assertEqual(job["steps"][0]["with"]["persist-credentials"],"false")

if __name__=="__main__":unittest.main()

