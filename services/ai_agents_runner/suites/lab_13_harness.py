"""Trusted acceptance harness for LAB-13 golden-set evaluation."""
import importlib.util
from pathlib import Path
def _load():
 p=Path("/workspace/solution.py"); s=importlib.util.spec_from_file_location("student_solution",p); m=importlib.util.module_from_spec(s); s.loader.exec_module(m); f=getattr(m,"evaluate_golden_set",None)
 if not callable(f): raise ValueError("Нужна функция evaluate_golden_set.")
 return f
def run_suite():
 checks=[]
 def rec(i,p,m): checks.append({"id":i,"passed":bool(p),"message":str(m)[:400]})
 try: evaluate=_load(); rec("interface",True,"evaluate_golden_set найдена.")
 except Exception as e:
  rec("interface",False,str(e)); return {"suite_version":"lab-13-v1","checks":checks,"stdout":"","stderr":""}
 cases=[{"id":f"case-{i}","expected":i} for i in range(1,5)]
 results=[{"id":f"case-{i}","passed":True} for i in range(1,5)]
 try:
  good=evaluate(cases,results,0.75)
  rec("unique_cases",isinstance(good,dict) and good.get("total")==4 and len({c["id"] for c in cases})==4,"Golden set должен содержать уникальные ID.")
  rec("pass_rate",isinstance(good,dict) and good.get("pass_rate")==1.0 and good.get("regression") is False,"Pass rate должен рассчитываться по совпадающим ID.")
  rec("wilson_interval",isinstance(good,dict) and 0<=good.get("wilson_low",-1)<=good.get("wilson_high",-1)<=1 and good.get("wilson_low")<1,"Нужен корректный интервал Уилсона.")
  bad=evaluate(cases,[{"id":"case-1","passed":True},{"id":"case-2","passed":True},{"id":"case-3","passed":False},{"id":"case-4","passed":False}],0.75)
  rec("regression_gate",isinstance(bad,dict) and bad.get("regression") is True and bad.get("pass_rate")==0.5,"Просадка ниже порога должна включать regression.")
 except Exception as e:
  for i in ("unique_cases","pass_rate","wilson_interval","regression_gate"): rec(i,False,type(e).__name__+": "+str(e))
 return {"suite_version":"lab-13-v1","checks":checks,"stdout":"","stderr":""}
if __name__=="__main__":
 import json; print(json.dumps(run_suite(),ensure_ascii=False,allow_nan=False))
