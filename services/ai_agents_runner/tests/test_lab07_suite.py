import importlib.util, unittest
from pathlib import Path
from unittest.mock import patch
p=Path(__file__).resolve().parents[1]/"suites"/"lab_07_harness.py"; s=importlib.util.spec_from_file_location("lab07",p); h=importlib.util.module_from_spec(s); s.loader.exec_module(h)
def compact_context(messages,decisions,open_tasks,facts,max_tokens):
 state={"decisions":decisions,"open_tasks":open_tasks,"facts":facts}
 import json
 def tokens(v): return (len(json.dumps(v,ensure_ascii=False))+3)//4
 if tokens(state)>max_tokens: return {"status":"budget_exceeded","messages":[] ,**state,"tokens_used":tokens(state),"decisions_lost":0,"compacted":False}
 result=list(messages); changed=False
 while tokens({"messages":result,**state})>max_tokens and result: result.pop(0); changed=True
 return {"messages":result,**state,"tokens_used":tokens({"messages":result,**state}),"decisions_lost":0,"compacted":changed}
class Tests(unittest.TestCase):
 def test_control(self):
  with patch.object(h,"_load",return_value=compact_context): r=h.run_suite()
  self.assertEqual(len(r["checks"]),5); self.assertTrue(all(x["passed"] for x in r["checks"]),r["checks"])
 def test_never_drops_decisions(self):
  r=compact_context(["x"*100],["keep"],[],[],1); self.assertEqual(r["decisions"],["keep"]); self.assertEqual(r["decisions_lost"],0)
if __name__=="__main__": unittest.main()
