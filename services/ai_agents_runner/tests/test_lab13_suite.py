import importlib.util, unittest
from pathlib import Path
from unittest.mock import patch
p=Path(__file__).resolve().parents[1]/"suites"/"lab_13_harness.py"; s=importlib.util.spec_from_file_location("lab13",p); h=importlib.util.module_from_spec(s); s.loader.exec_module(h)
def evaluate_golden_set(cases,results,min_pass_rate=0.8):
 ids=[c["id"] for c in cases]
 if len(ids)!=len(set(ids)): raise ValueError("duplicate IDs")
 by={r["id"]:bool(r.get("passed")) for r in results}; n=len(ids); k=sum(by.get(i,False) for i in ids); p=k/n if n else 0
 z=1.96; den=1+z*z/n if n else 1; center=(p+z*z/(2*n))/den if n else 0; margin=z*((p*(1-p)/n+z*z/(4*n*n))**0.5)/den if n else 0
 return {"total":n,"pass_rate":p,"wilson_low":max(0,center-margin),"wilson_high":min(1,center+margin),"regression":p<min_pass_rate}
class Tests(unittest.TestCase):
 def test_control(self):
  with patch.object(h,"_load",return_value=evaluate_golden_set): r=h.run_suite()
  self.assertEqual(len(r["checks"]),5); self.assertTrue(all(x["passed"] for x in r["checks"]),r["checks"])
 def test_duplicate_ids_rejected(self):
  with self.assertRaises(ValueError): evaluate_golden_set([{"id":"x"},{"id":"x"}],[])
if __name__=="__main__": unittest.main()
