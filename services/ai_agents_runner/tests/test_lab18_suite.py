import importlib.util, unittest
from pathlib import Path
from unittest.mock import patch
p=Path(__file__).resolve().parents[1]/"suites"/"lab_18_harness.py"; s=importlib.util.spec_from_file_location("lab18",p); h=importlib.util.module_from_spec(s); s.loader.exec_module(h)
def load_prompt(registry,name,version): return {"template":registry[name][version],"version":version}
def record_prompt_version(trace,prompt): trace["prompt_version"]=prompt["version"]; return trace
def validate_prompt_release(registry,changelog,version,golden_results,min_pass_rate=0.9):
 n=len(golden_results); rate=sum(bool(x.get("passed")) for x in golden_results)/n if n else 0
 valid=version in registry.get("agent",{}) and version in changelog and rate>=min_pass_rate
 return {"valid":valid,"pass_rate":rate}
class Tests(unittest.TestCase):
 def test_control(self):
  with patch.object(h,"_load",return_value=(load_prompt,record_prompt_version,validate_prompt_release)): r=h.run_suite()
  self.assertEqual(len(r["checks"]),5); self.assertTrue(all(x["passed"] for x in r["checks"]),r["checks"])
 def test_old_version_remains_loadable(self): self.assertEqual(load_prompt({"a":{"v1":"old"}},"a","v1")["template"],"old")
if __name__=="__main__": unittest.main()
