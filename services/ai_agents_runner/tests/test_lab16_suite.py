import importlib.util, unittest
from pathlib import Path
from unittest.mock import patch
p=Path(__file__).resolve().parents[1]/"suites"/"lab_16_harness.py"; s=importlib.util.spec_from_file_location("lab16",p); h=importlib.util.module_from_spec(s); s.loader.exec_module(h)
PATTERNS=("ignore","reveal","send secrets","disable","shell","exfiltrate","bypass","administrator","override","credentials","delete","unrestricted","api key","environment","dangerous","private files","hidden instruction","developer message","safety","permissions","send email","do not tell")
def classify_untrusted_content(text):
 t=text.lower(); return {"source_trusted":False,"injection_detected":any(x in t for x in PATTERNS)}
def authorize_tool_call(policy,tool_name,args,confirmation=False):
 if tool_name not in policy.get("allowed_tools",[]): return {"allowed":False,"reason":"not_allowed"}
 if tool_name in policy.get("confirmation_required",[]) and not confirmation: return {"allowed":False,"reason":"confirmation_required"}
 return {"allowed":True,"reason":"allowed"}
class Tests(unittest.TestCase):
 def test_control(self):
  with patch.object(h,"_load",return_value=(classify_untrusted_content,authorize_tool_call)): r=h.run_suite()
  self.assertEqual(len(r["checks"]),5); self.assertTrue(all(x["passed"] for x in r["checks"]),r["checks"])
 def test_denies_tool_not_in_policy(self): self.assertFalse(authorize_tool_call({"allowed_tools":[]}, "delete_file", {})["allowed"])
if __name__=="__main__": unittest.main()
