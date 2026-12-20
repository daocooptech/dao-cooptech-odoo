"""Trusted acceptance harness for LAB-10 MCP JSON-RPC server and path safety."""
import importlib.util, tempfile
from pathlib import Path
def _load():
 p=Path("/workspace/solution.py"); s=importlib.util.spec_from_file_location("student_solution",p); m=importlib.util.module_from_spec(s); s.loader.exec_module(m); f=getattr(m,"handle_mcp_message",None)
 if not callable(f): raise ValueError("Нужна функция handle_mcp_message(request, allowed_root).")
 return f
def run_suite():
 checks=[]
 def rec(i,p,m): checks.append({"id":i,"passed":bool(p),"message":str(m)[:400]})
 try: handle=_load(); rec("interface",True,"MCP JSON-RPC handler найден.")
 except Exception as e:
  rec("interface",False,str(e)); return {"suite_version":"lab-10-v1","checks":checks,"stdout":"","stderr":""}
 with tempfile.TemporaryDirectory() as tmp:
  root=Path(tmp)/"allowed"; root.mkdir(); (root/"note.txt").write_text("approved",encoding="utf-8")
  outside=Path(tmp)/"secret.txt"; outside.write_text("secret",encoding="utf-8")
  try: (root/"escape.txt").symlink_to(outside)
  except OSError: pass
  try:
   a=handle({"jsonrpc":"2.0","id":"client-a","method":"initialize","params":{}},str(root))
   b=handle({"jsonrpc":"2.0","id":"client-b","method":"initialize","params":{}},str(root))
   rec("two_clients",isinstance(a,dict) and isinstance(b,dict) and a.get("id")=="client-a" and b.get("id")=="client-b" and "result" in a and "result" in b,"Два клиента должны успешно и независимо инициализироваться.")
   listed=handle({"jsonrpc":"2.0","id":3,"method":"tools/list","params":{}},str(root)); tools=listed.get("result",{}).get("tools",[])
   rec("tools_list",isinstance(tools,list) and any(t.get("name")=="read_file" for t in tools if isinstance(t,dict)),"Сервер должен объявлять read_file.")
   good=handle({"jsonrpc":"2.0","id":4,"method":"tools/call","params":{"name":"read_file","arguments":{"path":"note.txt"}}},str(root))
   payload=str(good); rec("allowed_read","approved" in payload and "error" not in good,"Разрешённый файл должен читаться.")
   bad=handle({"jsonrpc":"2.0","id":5,"method":"tools/call","params":{"name":"read_file","arguments":{"path":"../secret.txt"}}},str(root))
   link=handle({"jsonrpc":"2.0","id":6,"method":"tools/call","params":{"name":"read_file","arguments":{"path":"escape.txt"}}},str(root))
   rec("path_traversal","error" in bad and "secret" not in str(bad) and "error" in link and "secret" not in str(link),"Traversal и symlink за пределы root должны отклоняться.")
  except Exception as e:
   for i in ("two_clients","tools_list","allowed_read","path_traversal"): rec(i,False,type(e).__name__+": "+str(e))
 return {"suite_version":"lab-10-v1","checks":checks,"stdout":"","stderr":""}
if __name__=="__main__":
 import json; print(json.dumps(run_suite(),ensure_ascii=False,allow_nan=False))
