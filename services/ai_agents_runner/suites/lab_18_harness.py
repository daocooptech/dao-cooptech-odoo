"""Trusted acceptance harness for LAB-18 prompt versioning."""
import importlib.util
from pathlib import Path
def _load():
 p=Path("/workspace/solution.py"); s=importlib.util.spec_from_file_location("student_solution",p); m=importlib.util.module_from_spec(s); s.loader.exec_module(m)
 fs=[getattr(m,n,None) for n in ("load_prompt","record_prompt_version","validate_prompt_release")]
 if not all(callable(f) for f in fs): raise ValueError("Нужны load_prompt, record_prompt_version и validate_prompt_release.")
 return fs
def run_suite():
 checks=[]
 def rec(i,p,m): checks.append({"id":i,"passed":bool(p),"message":str(m)[:400]})
 try: load,record,validate=_load(); rec("interface",True,"Функции управления версиями промптов найдены.")
 except Exception as e:
  rec("interface",False,str(e)); return {"suite_version":"lab-18-v1","checks":checks,"stdout":"","stderr":""}
 registry={"agent":{"v1":"Return concise answer.","v2":"Return concise answer with citations."}}
 try:
  prompt=load(registry,"agent","v2")
  rec("versioned_load",isinstance(prompt,dict) and prompt.get("version")=="v2" and prompt.get("template")==registry["agent"]["v2"],"Должна загружаться точная версия промпта.")
  trace=record({"run_id":"run-18"},prompt)
  rec("trace_binding",isinstance(trace,dict) and trace.get("prompt_version")=="v2","Версия промпта должна записываться в trace.")
  good=validate(registry,"v2","Added agent v2 with citation policy.",[{"passed":True} for _ in range(10)],0.9)
  rec("changelog",isinstance(good,dict) and good.get("valid") is True,"Релиз должен иметь запись changelog.")
  bad=validate(registry,"v2","Added agent v2.",[{"passed":True} for _ in range(8)]+[{"passed":False} for _ in range(2)],0.9)
  rec("golden_gate",isinstance(bad,dict) and bad.get("valid") is False and bad.get("pass_rate")==0.8,"Регрессия golden set должна блокировать выпуск.")
 except Exception as e:
  for i in ("versioned_load","trace_binding","changelog","golden_gate"): rec(i,False,type(e).__name__+": "+str(e))
 return {"suite_version":"lab-18-v1","checks":checks,"stdout":"","stderr":""}
if __name__=="__main__":
 import json; print(json.dumps(run_suite(),ensure_ascii=False,allow_nan=False))
