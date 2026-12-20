import importlib.util, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
p=Path(__file__).resolve().parents[1]/"suites"/"lab_10_harness.py"; s=importlib.util.spec_from_file_location("lab10",p); h=importlib.util.module_from_spec(s); s.loader.exec_module(h)
def handle(req,allowed_root):
 from pathlib import Path
 root=Path(allowed_root).resolve(); method=req.get("method"); rid=req.get("id")
 if method=="initialize": return {"jsonrpc":"2.0","id":rid,"result":{"protocolVersion":"2025-03-26","serverInfo":{"name":"test","version":"1"},"capabilities":{"tools":{}}}}
 if method=="tools/list": return {"jsonrpc":"2.0","id":rid,"result":{"tools":[{"name":"read_file","inputSchema":{"type":"object"}}]}}
 if method=="tools/call":
  p=(root/req.get("params",{}).get("arguments",{}).get("path","")).resolve()
  try: p.relative_to(root)
  except ValueError: return {"jsonrpc":"2.0","id":rid,"error":{"code":-32000,"message":"forbidden"}}
  if not p.is_file(): return {"jsonrpc":"2.0","id":rid,"error":{"code":-32000,"message":"not found"}}
  return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":p.read_text()}]}}
 return {"jsonrpc":"2.0","id":rid,"error":{"code":-32601,"message":"method not found"}}
class Tests(unittest.TestCase):
 def test_control(self):
  with patch.object(h,"_load",return_value=handle): r=h.run_suite()
  self.assertEqual(len(r["checks"]),5); self.assertTrue(all(x["passed"] for x in r["checks"]),r["checks"])
 def test_traversal_denied(self):
  with tempfile.TemporaryDirectory() as d:
   root=Path(d)/"root"; root.mkdir(); (Path(d)/"secret").write_text("x")
   r=handle({"id":1,"method":"tools/call","params":{"arguments":{"path":"../secret"}}},root)
   self.assertIn("error",r)
if __name__=="__main__": unittest.main()
