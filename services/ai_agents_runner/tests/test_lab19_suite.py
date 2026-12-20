import importlib.util, hashlib, unittest
from pathlib import Path
from unittest.mock import patch
p=Path(__file__).resolve().parents[1]/"suites"/"lab_19_harness.py"; s=importlib.util.spec_from_file_location("lab19",p); h=importlib.util.module_from_spec(s); s.loader.exec_module(h)
def select_variant(request_id,percentage):
 n=int(hashlib.sha256(request_id.encode()).hexdigest()[:8],16)%100
 return "canary" if n<percentage else "stable"
def should_rollback(metrics,thresholds):
 return metrics["error_rate"]>thresholds["max_error_rate"] or metrics["p95_latency_ms"]>thresholds["max_p95_latency_ms"] or metrics["pass_rate"]<thresholds["min_pass_rate"]
def rollback(current_version,stable_version): return {"active_version":stable_version,"rolled_back":current_version!=stable_version}
class Tests(unittest.TestCase):
 def test_control(self):
  with patch.object(h,"_load",return_value=(select_variant,should_rollback,rollback)): r=h.run_suite()
  self.assertEqual(len(r["checks"]),5); self.assertTrue(all(x["passed"] for x in r["checks"]),r["checks"])
 def test_bad_metrics_trigger_rollback(self): self.assertTrue(should_rollback({"error_rate":.2,"p95_latency_ms":2000,"pass_rate":.5},{"max_error_rate":.05,"max_p95_latency_ms":1000,"min_pass_rate":.9}))
if __name__=="__main__": unittest.main()
