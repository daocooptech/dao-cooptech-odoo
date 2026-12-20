import importlib.util, unittest
from pathlib import Path
from unittest.mock import patch
p=Path(__file__).resolve().parents[1]/"suites"/"lab_12_harness.py"; s=importlib.util.spec_from_file_location("lab12",p); h=importlib.util.module_from_spec(s); s.loader.exec_module(h)
def sandbox_config(): return {"user":"65534:65534","network":False,"read_only":True,"secrets_mounted":False,"no_new_privileges":True,"capabilities":[],"memory_mb":128,"timeout_seconds":15,"cpu":0.5}
def validate_sandbox_report(r):
 bad=[]
 if str(r.get("user","")).lower() in ("root","0","0:0",""): bad.append("root")
 if r.get("network") is not False: bad.append("network")
 if r.get("read_only") is not True or r.get("secrets_mounted") is not False: bad.append("filesystem")
 if r.get("no_new_privileges") is not True or r.get("capabilities")!=[]: bad.append("privileges")
 if not 32<=r.get("memory_mb",0)<=128 or not 1<=r.get("timeout_seconds",0)<=15 or not 0<r.get("cpu",0)<=0.5: bad.append("resources")
 return {"passed":not bad,"violations":bad}
class Tests(unittest.TestCase):
 def test_control(self):
  with patch.object(h,"_load",return_value=(sandbox_config,validate_sandbox_report)): r=h.run_suite()
  self.assertEqual(len(r["checks"]),5); self.assertTrue(all(x["passed"] for x in r["checks"]),r["checks"])
 def test_root_is_rejected(self): self.assertFalse(validate_sandbox_report(dict(sandbox_config(),user="root"))["passed"])
if __name__=="__main__": unittest.main()
