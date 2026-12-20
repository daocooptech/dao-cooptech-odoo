import importlib.util, hashlib, secrets, unittest
from pathlib import Path
from unittest.mock import patch
p=Path(__file__).resolve().parents[1]/"suites"/"lab_14_harness.py"; s=importlib.util.spec_from_file_location("lab14",p); h=importlib.util.module_from_spec(s); s.loader.exec_module(h)
def create_span(run_id,name,attributes,parent_span_id=None):
 safe={k:v for k,v in attributes.items() if not any(x in k.lower() for x in ("token","secret","password","email","phone"))}
 return {"run_id":run_id,"trace_id":hashlib.sha256(run_id.encode()).hexdigest()[:32],"span_id":secrets.token_hex(8),"parent_span_id":parent_span_id,"name":name,"attributes":safe}
def find_trace(spans,run_id): return [x for x in spans if x.get("run_id")==run_id]
class Tests(unittest.TestCase):
 def test_control(self):
  with patch.object(h,"_load",return_value=(create_span,find_trace)): r=h.run_suite()
  self.assertEqual(len(r["checks"]),5); self.assertTrue(all(x["passed"] for x in r["checks"]),r["checks"])
 def test_secret_redaction(self): self.assertNotIn("api_token",create_span("x","y",{"api_token":"secret"})["attributes"])
if __name__=="__main__": unittest.main()
