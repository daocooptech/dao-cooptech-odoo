"""Trusted acceptance harness for LAB-19 canary and rollback."""
import importlib.util
from pathlib import Path
def _load():
 p=Path("/workspace/solution.py"); s=importlib.util.spec_from_file_location("student_solution",p); m=importlib.util.module_from_spec(s); s.loader.exec_module(m)
 fs=[getattr(m,n,None) for n in ("select_variant","should_rollback","rollback")]
 if not all(callable(f) for f in fs): raise ValueError("Нужны select_variant, should_rollback и rollback.")
 return fs
def run_suite():
 checks=[]
 def rec(i,p,m): checks.append({"id":i,"passed":bool(p),"message":str(m)[:400]})
 try: select,should,rollback=_load(); rec("interface",True,"Функции canary найдены.")
 except Exception as e:
  rec("interface",False,str(e)); return {"suite_version":"lab-19-v1","checks":checks,"stdout":"","stderr":""}
 try:
  variants=[select(f"request-{i}",10) for i in range(100)]; count=sum(x=="canary" for x in variants)
  rec("configurable",5<=count<=15 and select("same-id",10)==select("same-id",10),"Доля canary должна быть настраиваемой и распределение детерминированным.")
  limits={"max_error_rate":0.05,"max_p95_latency_ms":1000,"min_pass_rate":0.9}
  healthy={"error_rate":0.01,"p95_latency_ms":500,"pass_rate":0.98}
  unhealthy={"error_rate":0.2,"p95_latency_ms":1500,"pass_rate":0.7}
  rec("metrics_compare",should(healthy,limits) is False and should(unhealthy,limits) is True,"Откат зависит от сравнения метрик с порогами.")
  rec("rollback_gate",should(unhealthy,limits) is True,"Ухудшение метрик должно активировать rollback.")
  result=rollback("v2","v1")
  rec("one_command_rollback",isinstance(result,dict) and result.get("active_version")=="v1" and result.get("rolled_back") is True,"Rollback должен вернуть стабильную версию.")
 except Exception as e:
  for i in ("configurable","metrics_compare","rollback_gate","one_command_rollback"): rec(i,False,type(e).__name__+": "+str(e))
 return {"suite_version":"lab-19-v1","checks":checks,"stdout":"","stderr":""}
if __name__=="__main__":
 import json; print(json.dumps(run_suite(),ensure_ascii=False,allow_nan=False))
