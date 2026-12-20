"""Trusted acceptance harness for LAB-15 supervisor and specialist roles."""
import importlib.util
from pathlib import Path
def _load():
 p=Path("/workspace/solution.py"); s=importlib.util.spec_from_file_location("student_solution",p); m=importlib.util.module_from_spec(s); s.loader.exec_module(m)
 a=getattr(m,"supervise",None); b=getattr(m,"compare_strategies",None)
 if not callable(a) or not callable(b): raise ValueError("Нужны supervise и compare_strategies.")
 return a,b
def run_suite():
 checks=[]
 def rec(i,p,m): checks.append({"id":i,"passed":bool(p),"message":str(m)[:400]})
 try: supervise,compare=_load(); rec("interface",True,"Функции супервизора найдены.")
 except Exception as e:
  rec("interface",False,str(e)); return {"suite_version":"lab-15-v1","checks":checks,"stdout":"","stderr":""}
 agents={"researcher":lambda task:{"result":"facts","cost":1},"reviewer":lambda task:{"result":"checked","cost":1}}
 tasks=[{"id":"t1","role":"researcher","goal":"collect facts"},{"id":"t2","role":"reviewer","goal":"verify facts"}]
 try:
  result=supervise(tasks,agents,{"max_calls":3,"max_cost":3})
  items=result.get("results",[]) if isinstance(result,dict) else []
  rec("role_routing",len(items)==2 and {x.get("role") for x in items}=={"researcher","reviewer"},"Задачи должны направляться специализированным ролям.")
  rec("supervisor_budget",isinstance(result,dict) and type(result.get("steps_used")) is int and result["steps_used"]<=3 and result.get("cost",99)<=3,"Супервизор обязан соблюдать бюджет.")
  degraded=supervise([{"id":"t3","role":"offline","goal":"test"}],agents,{"max_calls":1,"max_cost":1})
  rec("unavailable_role",isinstance(degraded,dict) and degraded.get("status") in ("degraded","partial","failed") and "offline" in degraded.get("unavailable_roles",[]),"Недоступность роли должна обрабатываться явно.")
  single=[{"passed":True,"duration":10,"cost":2} for _ in range(20)]
  multi=[{"passed":True,"duration":8,"cost":3} for _ in range(20)]
  metrics=compare(single,multi)
  rec("comparison",isinstance(metrics,dict) and metrics.get("tasks_count")==20 and metrics.get("recommendation") in ("multi","single","no_clear_benefit"),"Сравнение одиночной и мультиагентной схемы должно учитывать 20 задач.")
 except Exception as e:
  for i in ("role_routing","supervisor_budget","unavailable_role","comparison"): rec(i,False,type(e).__name__+": "+str(e))
 return {"suite_version":"lab-15-v1","checks":checks,"stdout":"","stderr":""}
if __name__=="__main__":
 import json; print(json.dumps(run_suite(),ensure_ascii=False,allow_nan=False))
