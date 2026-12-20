"""Trusted acceptance harness for LAB-20 failure classification."""
import importlib.util
from pathlib import Path
def _load():
 p=Path("/workspace/solution.py"); s=importlib.util.spec_from_file_location("student_solution",p); m=importlib.util.module_from_spec(s); s.loader.exec_module(m); f=getattr(m,"classify_failure",None)
 if not callable(f): raise ValueError("Нужна функция classify_failure.")
 return f
def run_suite():
 checks=[]
 def rec(i,p,m): checks.append({"id":i,"passed":bool(p),"message":str(m)[:400]})
 try: classify=_load(); rec("interface",True,"classify_failure найдена.")
 except Exception as e:
  rec("interface",False,str(e)); return {"suite_version":"lab-20-v1","checks":checks,"stdout":"","stderr":""}
 examples=[]
 for i in range(6): examples.append({"run_id":f"timeout-{i}","error":"execution timeout"})
 for i in range(6): examples.append({"run_id":f"tool-{i}","error":"tool call returned 500"})
 for i in range(6): examples.append({"run_id":f"budget-{i}","error":"budget exceeded"})
 for i in range(6): examples.append({"run_id":f"output-{i}","error":"invalid JSON output"})
 for i in range(6): examples.append({"run_id":f"unknown-{i}","error":"strange unclassified failure"})
 try:
  results=[classify(x) for x in examples]
  expected=["timeout"]*6+["tool_error"]*6+["budget_exceeded"]*6+["invalid_output"]*6+["unknown"]*6
  rec("taxonomy",len(results)==30 and all(x.get("category")==e for x,e in zip(results,expected)),"Классификатор должен различать типовые категории.")
  rec("coverage_30",len(results)==30 and all(x.get("run_id")==e["run_id"] for x,e in zip(results,examples)),"Каждый из 30 примеров должен сохранять run_id.")
  rec("explanations",all(isinstance(x.get("next_step"),str) and bool(x["next_step"]) and 0<=x.get("confidence",-1)<=1 for x in results),"Для каждого предсказания нужны следующий шаг и confidence 0–1.")
  unknown=classify({"run_id":"new-1","error":"brand new unknown fault"})
  rec("unknown_safe",isinstance(unknown,dict) and unknown.get("category")=="unknown" and unknown.get("confidence",1)<=0.5,"Неизвестный отказ должен возвращать unknown с низкой уверенностью.")
 except Exception as e:
  for i in ("taxonomy","coverage_30","explanations","unknown_safe"): rec(i,False,type(e).__name__+": "+str(e))
 return {"suite_version":"lab-20-v1","checks":checks,"stdout":"","stderr":""}
if __name__=="__main__":
 import json; print(json.dumps(run_suite(),ensure_ascii=False,allow_nan=False))
