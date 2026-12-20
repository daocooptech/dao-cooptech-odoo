import importlib.util, unittest
from pathlib import Path
from unittest.mock import patch
p=Path(__file__).resolve().parents[1]/"suites"/"lab_17_harness.py"; s=importlib.util.spec_from_file_location("lab17",p); h=importlib.util.module_from_spec(s); s.loader.exec_module(h)
def run_with_budget(request,budget,cache,prompt_version,compute):
 key=(prompt_version,request)
 if key in cache: return {"result":cache[key],"cached":True,"cost":0.0,"stopped":False}
 result=compute(request)
 if result.get("cost",0)>budget: return {"result":None,"cached":False,"cost":0.0,"stopped":True}
 cache[key]=result.get("result")
 return {"result":result.get("result"),"cached":False,"cost":result.get("cost",0),"stopped":False}
def cost_per_success(runs):
 ok=[x for x in runs if x.get("success")]; return sum(x.get("cost",0) for x in runs)/len(ok) if ok else 0
class Tests(unittest.TestCase):
 def test_control(self):
  with patch.object(h,"_load",return_value=(run_with_budget,cost_per_success)): r=h.run_suite()
  self.assertEqual(len(r["checks"]),5); self.assertTrue(all(x["passed"] for x in r["checks"]),r["checks"])
 def test_prompt_version_in_cache_key(self):
  cache={}; calls=[]; f=lambda x:calls.append(x) or {"result":"x","cost":1}
  run_with_budget("q",2,cache,"v1",f); run_with_budget("q",2,cache,"v2",f); self.assertEqual(len(calls),2)
if __name__=="__main__": unittest.main()
