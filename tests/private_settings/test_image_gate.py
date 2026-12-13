"""Operator gate delta only; no Docker, PostgreSQL, browser, or remote calls."""
import ast,importlib.util,json,os,subprocess,tempfile,unittest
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
        doc=workflow(QA);ref="refs/heads/codex/teraflow-operator-image-20261213"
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
        self.assertIn(g.BASE,job["steps"][1]["run"]);self.assertIn("refs/remotes/origin/main",job["steps"][1]["run"])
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
if __name__=="__main__":unittest.main()
