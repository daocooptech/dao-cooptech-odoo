import unittest
from unittest.mock import patch
import importlib.util
from pathlib import Path
p=Path(__file__).resolve().parents[1]/"suites"/"lab_08_harness.py"; s=importlib.util.spec_from_file_location("lab08",p); h=importlib.util.module_from_spec(s); s.loader.exec_module(h)
def save(store,episode):
 if not isinstance(episode,dict) or episode.get("status")!="completed" or not episode.get("result"): return False
 store.append(dict(episode)); return True
def retrieve(store,query,limit=3):
 terms=set(query.lower().split()); ranked=[]
 for ep in store:
  body=" ".join(str(ep.get(k,"")) for k in ("goal","context","result")).lower(); score=sum(t in body for t in terms)
  if score: ranked.append((score,ep))
 return [ep for _,ep in sorted(ranked,key=lambda x:x[0],reverse=True)[:limit]]
def build(episodes,max_items=3): return list(episodes[:max(0,max_items)])
def measure(before,after): return {"steps_saved":before-after}
class Tests(unittest.TestCase):
 def test_control(self):
  with patch.object(h,"_load",return_value=(save,retrieve,build,measure)): r=h.run_suite()
  self.assertEqual(len(r["checks"]),5); self.assertTrue(all(x["passed"] for x in r["checks"]),r["checks"])
 def test_failed_episode_rejected(self):
  store=[]; self.assertFalse(save(store,{"status":"failed","result":""})); self.assertEqual(store,[])
if __name__=="__main__": unittest.main()
