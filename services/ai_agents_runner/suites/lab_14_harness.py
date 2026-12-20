"""Trusted acceptance harness for LAB-14 trace propagation and redaction."""
import importlib.util,re
from pathlib import Path
def _load():
 p=Path("/workspace/solution.py"); s=importlib.util.spec_from_file_location("student_solution",p); m=importlib.util.module_from_spec(s); s.loader.exec_module(m)
 a=getattr(m,"create_span",None); b=getattr(m,"find_trace",None)
 if not callable(a) or not callable(b): raise ValueError("Нужны create_span и find_trace.")
 return a,b
def run_suite():
 checks=[]
 def rec(i,p,m): checks.append({"id":i,"passed":bool(p),"message":str(m)[:400]})
 try: create,find=_load(); rec("interface",True,"Функции трассировки найдены.")
 except Exception as e:
  rec("interface",False,str(e)); return {"suite_version":"lab-14-v1","checks":checks,"stdout":"","stderr":""}
 try:
  root=create("run-123","model.request",{"model":"test","api_token":"secret-value","email":"user@example.test"})
  child=create("run-123","tool.call",{"tool":"search"},root.get("span_id"))
  spans=[root,child]; found=find(spans,"run-123")
  rec("run_id",isinstance(found,list) and len(found)==2 and all(x.get("run_id")=="run-123" for x in found),"Все события должны находиться по run_id.")
  rec("trace_link",isinstance(root,dict) and isinstance(child,dict) and root.get("trace_id")==child.get("trace_id") and re.fullmatch(r"[0-9a-f]{32}",str(root.get("trace_id",""))) is not None and child.get("parent_span_id")==root.get("span_id"),"Spans должны разделять trace_id и сохранять parent-child.")
  attrs=root.get("attributes",{}) if isinstance(root,dict) else {}
  rec("redaction",isinstance(attrs,dict) and "api_token" not in attrs and "email" not in attrs and "secret-value" not in str(attrs) and "user@example.test" not in str(attrs),"Секреты и персональные данные не должны попадать в атрибуты.")
  rec("span_ids",isinstance(root,dict) and isinstance(child,dict) and root.get("span_id")!=child.get("span_id") and all(re.fullmatch(r"[0-9a-f]{16}",str(x.get("span_id",""))) for x in (root,child)),"Каждый span должен иметь уникальный 16-символьный span_id.")
 except Exception as e:
  for i in ("run_id","trace_link","redaction","span_ids"): rec(i,False,type(e).__name__+": "+str(e))
 return {"suite_version":"lab-14-v1","checks":checks,"stdout":"","stderr":""}
if __name__=="__main__":
 import json; print(json.dumps(run_suite(),ensure_ascii=False,allow_nan=False))
