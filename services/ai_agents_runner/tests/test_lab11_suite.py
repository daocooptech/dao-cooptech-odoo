import importlib.util, unittest
from pathlib import Path
from unittest.mock import patch
p=Path(__file__).resolve().parents[1]/"suites"/"lab_11_harness.py"; s=importlib.util.spec_from_file_location("lab11",p); h=importlib.util.module_from_spec(s); s.loader.exec_module(h)
def rerank(query,chunks):
 terms=set(query.lower().split()); return sorted(chunks,key=lambda x:sum(t in x["text"].lower() for t in terms),reverse=True)
def validate(answer,chunks):
 import re
 ids={x.get("source_id") for x in chunks}; cited=re.findall(r"\[([^\]]+)\]",answer); valid=bool(cited) and all(x in ids for x in cited)
 return {"valid":valid,"uncited_claims":[] if valid else ["claim without valid citation"]}
class Tests(unittest.TestCase):
 def test_control(self):
  with patch.object(h,"_load",return_value=(rerank,validate)): r=h.run_suite()
  self.assertEqual(len(r["checks"]),5); self.assertTrue(all(x["passed"] for x in r["checks"]),r["checks"])
 def test_unknown_source_rejected(self): self.assertFalse(validate("claim [missing]",[{"source_id":"doc-1"}])["valid"])
if __name__=="__main__": unittest.main()
