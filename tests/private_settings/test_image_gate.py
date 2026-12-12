"""Delta-only proof for the account image recipe; no Docker or DB started."""
import ast,importlib.util,os,subprocess,tempfile,unittest,json,re
from pathlib import Path
import yaml
P=Path(__file__).resolve().parent
# Fixture-only Git objects must not depend on a hosted runner Git identity.
os.environ.update(GIT_AUTHOR_NAME="Fixture Guard",GIT_AUTHOR_EMAIL="fixture@invalid",GIT_COMMITTER_NAME="Fixture Guard",GIT_COMMITTER_EMAIL="fixture@invalid")
spec=importlib.util.spec_from_file_location("account_gate",P/"image_gate.py");g=importlib.util.module_from_spec(spec);spec.loader.exec_module(g)
REPO=Path(os.getenv("ACCOUNT_GATE_REPO",".")).resolve()
QA=os.getenv("ACCOUNT_GATE_QA")or subprocess.check_output(["git","rev-parse","HEAD"],cwd=REPO,text=True).strip()
def git(*args,input=None,env=None):
 return subprocess.check_output(["git",*args],input=input,cwd=REPO,env=env)
def tree_change(path,data,mode="100644",parent=None):
 with tempfile.TemporaryDirectory(prefix="account-guard-")as tmp:
  env={**os.environ,"GIT_INDEX_FILE":str(Path(tmp)/"index")}
  git("read-tree",QA,env=env)
  blob=git("hash-object","-w","--stdin",input=data).decode().strip()
  git("update-index","--add","--cacheinfo",mode+","+blob+","+path,env=env)
  tree=git("write-tree",env=env).decode().strip()
  return git("commit-tree",tree,"-p",parent or g.BASE,input=b"Private negative guard fixture\n").decode().strip()
def load_workflow(path):
 d=yaml.safe_load(path.read_text())
 if True in d:d["on"]=d.pop(True)
 return d
class GuardDelta(unittest.TestCase):
 def test_expected_product_and_direct_base(self):self.assertEqual(g.source(REPO,QA)["product_files"],33)
 def test_wrong_parent_rejected(self):
  sha=git("commit-tree",git("rev-parse",QA+"^{tree}").decode().strip(),"-p",QA,input=b"Private invalid parent\n").decode().strip()
  with self.assertRaisesRegex(g.GateError,"BASE_PARENT_CHANGED"):g.source(REPO,sha)
 def test_changed_blob_rejected(self):
  path=next(iter(g.PRODUCT));sha=tree_change(path,git("show",QA+":"+path)+b"\n# changed\n")
  with self.assertRaisesRegex(g.GateError,"PRODUCT_HASH_CHANGED"):g.source(REPO,sha)
 def test_symlink_rejected(self):
  path=next(iter(g.PRODUCT));sha=tree_change(path,b"elsewhere",mode="120000")
  with self.assertRaisesRegex(g.GateError,"PRODUCT_MODE_CHANGED"):g.source(REPO,sha)
 def test_extra_path_rejected(self):
  sha=tree_change("docs/not-approved.txt",b"synthetic")
  with self.assertRaisesRegex(g.GateError,"SOURCE_SCOPE_CHANGED"):g.source(REPO,sha)
 def test_deleted_product_rejected(self):
  with tempfile.TemporaryDirectory(prefix="account-guard-")as tmp:
   env={**os.environ,"GIT_INDEX_FILE":str(Path(tmp)/"index")};git("read-tree",QA,env=env);git("update-index","--force-remove",next(iter(g.PRODUCT)),env=env);tree=git("write-tree",env=env).decode().strip();sha=git("commit-tree",tree,"-p",g.BASE,input=b"Private deletion\n").decode().strip()
  with self.assertRaisesRegex(g.GateError,"SOURCE_SCOPE_CHANGED"):g.source(REPO,sha)
class WorkflowDelta(unittest.TestCase):
 def setUp(self):
  self.workflow=yaml.safe_load(git("show",QA+":.github/workflows/uji.yml"));self.workflow["on"]=self.workflow.pop(True)
 def selected(self,event,ref,scope,attempt="1"):
  values={"github.event_name":event,"github.ref":ref,"inputs.cakupan":scope,"github.run_attempt":attempt}
  out=[]
  for name,job in self.workflow["jobs"].items():
   expr=job["if"].removeprefix("${{").removesuffix("}}").strip().replace("&&"," and ").replace("||"," or ")
   for k,v in values.items():expr=expr.replace(k,repr(v))
   t=ast.parse(expr,mode="eval");allowed=(ast.Expression,ast.BoolOp,ast.And,ast.Or,ast.Compare,ast.Eq,ast.Constant)
   if not all(isinstance(x,allowed)for x in ast.walk(t)):raise AssertionError("unrecognized expression")
   if eval(compile(t,"<bounded-if>","eval"),{"__builtins__":{}}):out.append(name)
  return out
 def test_one_manual_job_only(self):
  ref="refs/heads/codex/teraflow-settings-account-image-budget-20261212";self.assertEqual(self.selected("workflow_dispatch",ref,"pengaturan-akun-image"),["pengaturan-akun-image"])
  for event,r,attempt in [("push",ref,"1"),("workflow_dispatch","refs/heads/main","1"),("workflow_dispatch",ref,"2")]:self.assertEqual(self.selected(event,r,"pengaturan-akun-image",attempt),[])
 def test_existing_jobs_events_defaults_unchanged(self):
  d=yaml.safe_load(git("show",g.BASE+":.github/workflows/uji.yml"));d["on"]=d.pop(True)
  self.assertEqual({k:v for k,v in self.workflow["jobs"].items()if k!="pengaturan-akun-image"},d["jobs"]);self.assertEqual(self.workflow["on"]["push"],d["on"]["push"]);self.assertNotIn("pull_request",self.workflow["on"])
  self.assertEqual(self.workflow["on"]["workflow_dispatch"]["inputs"]["cakupan"]["default"],"semua")
  self.assertIs(self.workflow["on"]["workflow_dispatch"]["inputs"]["cakupan"]["required"],True)
 def test_configured_budget_accepted_by_real_gate(self):
  import shlex
  job=self.workflow["jobs"]["pengaturan-akun-image"]
  command=next(x["run"]for x in job["steps"]if "--execute"in x.get("run",""))
  args=shlex.split(command);seconds=int(args[args.index("--budget")+1])
  self.assertEqual(seconds,2400)
  budget=g.Budget(seconds,clock=lambda:100)
  self.assertEqual(budget.seconds(10),10)
  with self.assertRaisesRegex(g.GateError,"BUDGET_OUT_OF_RANGE"):g.Budget(2700)
 def test_limits_and_current_main_guard(self):
  job=self.workflow["jobs"]["pengaturan-akun-image"];self.assertEqual(job["timeout-minutes"],50);self.assertEqual(job["permissions"],{"contents":"read"});self.assertFalse(job["concurrency"]["cancel-in-progress"]);self.assertNotIn("env",job)
  self.assertIn(g.BASE,job["steps"][1]["run"]);self.assertIn("refs/remotes/origin/main",job["steps"][1]["run"]);self.assertEqual(g.ARTIFACT_AGGREGATE,262144)
  upload=next(s for s in job["steps"]if s.get("uses")=="actions/upload-artifact@v4");self.assertEqual(str(upload["with"]["retention-days"]),"1")
  self.assertTrue(any(s.get("if")=="always()"and"--cleanup-only"in s.get("run","")for s in job["steps"]))
if __name__=="__main__":unittest.main()
