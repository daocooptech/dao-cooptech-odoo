"""Trusted acceptance harness for LAB-17 budget and versioned cache."""
import importlib.util
from pathlib import Path
def _load():
 p=Path("/workspace/solution.py"); s=importlib.util.spec_from_file_location("student_solution",p); m=importlib.util.module_from_spec(s); s.loader.exec_module(m)
 a=getattr(m,"run_with_budget",None); b=getattr(m,"cost_per_success",None)
 if not callable(a) or not callable(b): raise ValueError("Нужны run_with_budget и cost_per_success.")
 return a,b
def run_suite():
 checks=[]
 def rec(i,p,m): checks.append({"id":i,"passed":bool(p),"message":str(m)[:400]})
 try: run,cost=_load(); rec("interface",True,"Функции бюджета и кэша найдены.")
 except Exception as e:
  rec("interface",False,str(e)); return {"suite_version":"lab-17-v1","checks":checks,"stdout":"","stderr":""}
 calls=[]
 def compute(request): calls.append(request); return {"result":"answer:"+request,"cost":1.0}
 try:
  cache={}; first=run("question",1.0,cache,"prompt-v1",compute); second=run("question",1.0,cache,"prompt-v1",compute)
  rec("cache_hit",first.get("cached") is False and second.get("cached") is True and len(calls)==1,"Повторный запрос должен обслуживаться из кэша.")
  changed=run("question",0.5,cache,"prompt-v2",compute)
  rec("versioned_cache",changed.get("stopped") is True and changed.get("cached") is False and len(calls)==2,"Смена версии промпта должна обходить старый кэш.")
  stopped=run("new question",0.5,{}, "prompt-v1",compute)
  rec("budget_stop",stopped.get("stopped") is True and stopped.get("result") is None,"Превышение бюджета должно останавливать запуск до вычисления.")
  metric=cost([{"cost":1.0,"success":True},{"cost":0.0,"success":True},{"cost":1.0,"success":False}])
  rec("cost_per_success",type(metric) in (int,float) and abs(metric-1.0)<1e-9,"Стоимость успеха должна учитывать только успешные результаты в знаменателе.")
 except Exception as e:
  for i in ("cache_hit","versioned_cache","budget_stop","cost_per_success"): rec(i,False,type(e).__name__+": "+str(e))
 return {"suite_version":"lab-17-v1","checks":checks,"stdout":"","stderr":""}
if __name__=="__main__":
 import json; print(json.dumps(run_suite(),ensure_ascii=False,allow_nan=False))
