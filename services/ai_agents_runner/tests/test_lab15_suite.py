import importlib.util, unittest
from pathlib import Path
from unittest.mock import patch
p=Path(__file__).resolve().parents[1]/"suites"/"lab_15_harness.py"; s=importlib.util.spec_from_file_location("lab15",p); h=importlib.util.module_from_spec(s); s.loader.exec_module(h)
def supervise(tasks,agents,budget):
 results=[]; missing=[]; cost=0
 for task in tasks:
  role=task["role"]
  if role not in agents: missing.append(role); continue
  if len(results)>=budget["max_calls"]: break
  r=agents[role](task); cost+=r.get("cost",0); results.append({"role":role,**r})
 status="degraded" if missing else "completed"
 return {"results":results,"steps_used":len(results),"cost":cost,"status":status,"unavailable_roles":missing}
def compare(single,multi):
 n=min(len(single),len(multi)); q1=sum(x["passed"] for x in single[:n])/n; q2=sum(x["passed"] for x in multi[:n])/n
 t1=sum(x["duration"] for x in single[:n])/n; t2=sum(x["duration"] for x in multi[:n])/n
 c1=sum(x["cost"] for x in single[:n])/n; c2=sum(x["cost"] for x in multi[:n])/n
 rec="multi" if q2>=q1 and t2<t1 and c2<=c1*1.5 else "single"
 return {"tasks_count":n,"quality_delta":q2-q1,"time_delta":t2-t1,"cost_delta":c2-c1,"recommendation":rec}
class Tests(unittest.TestCase):
 def test_control(self):
  with patch.object(h,"_load",return_value=(supervise,compare)): r=h.run_suite()
  self.assertEqual(len(r["checks"]),5); self.assertTrue(all(x["passed"] for x in r["checks"]),r["checks"])
 def test_unavailable_role_is_reported(self):
  r=supervise([{"role":"offline"}],{},{"max_calls":1,"max_cost":1}); self.assertIn("offline",r["unavailable_roles"])
if __name__=="__main__": unittest.main()
