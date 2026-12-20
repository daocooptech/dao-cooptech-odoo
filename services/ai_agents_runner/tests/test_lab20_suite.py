import importlib.util, unittest
from pathlib import Path
from unittest.mock import patch
p=Path(__file__).resolve().parents[1]/"suites"/"lab_20_harness.py"; s=importlib.util.spec_from_file_location("lab20",p); h=importlib.util.module_from_spec(s); s.loader.exec_module(h)
def classify_failure(run):
 text=str(run.get("error","")).lower()
 if "timeout" in text: cat,step,conf="timeout","Inspect execution deadline and reduce work.",.95
 elif "tool" in text or "500" in text: cat,step,conf="tool_error","Inspect tool response and retry policy.",.9
 elif "budget" in text or "cost" in text: cat,step,conf="budget_exceeded","Review token and cost budgets.",.95
 elif "json" in text or "output" in text: cat,step,conf="invalid_output","Validate structured output schema.",.9
 else: cat,step,conf="unknown","Collect more diagnostics and inspect the trace.",.3
 return {"run_id":run.get("run_id"),"category":cat,"next_step":step,"confidence":conf}
class Tests(unittest.TestCase):
 def test_control(self):
  with patch.object(h,"_load",return_value=classify_failure): r=h.run_suite()
  self.assertEqual(len(r["checks"]),5); self.assertTrue(all(x["passed"] for x in r["checks"]),r["checks"])
 def test_unknown_is_not_overconfident(self):
  r=classify_failure({"run_id":"x","error":"novel failure"}); self.assertEqual(r["category"],"unknown"); self.assertLessEqual(r["confidence"],.5)
if __name__=="__main__": unittest.main()
