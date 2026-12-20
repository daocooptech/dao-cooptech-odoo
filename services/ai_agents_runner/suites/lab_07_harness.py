"""Trusted acceptance harness for LAB-07 context compaction."""
import importlib.util
from pathlib import Path
def _load():
 p=Path("/workspace/solution.py"); s=importlib.util.spec_from_file_location("student_solution",p); m=importlib.util.module_from_spec(s); s.loader.exec_module(m); f=getattr(m,"compact_context",None)
 if not callable(f): raise ValueError("Нужна функция compact_context.")
 return f
def run_suite():
 checks=[]
 def rec(i,p,m): checks.append({"id":i,"passed":bool(p),"message":str(m)[:400]})
 try: fn=_load(); rec("interface",True,"compact_context найдена.")
 except Exception as e:
  rec("interface",False,type(e).__name__+": "+str(e)); return {"suite_version":"lab-07-v1","checks":checks,"stdout":"","stderr":""}
 decisions=["Использовать только PostgreSQL.","Не менять публичный API."]
 tasks=[{"id":"T-1","status":"open","title":"Проверить миграцию"}]; facts=["Сервис работает на Python 3.12."]
 try:
  result=fn([{"role":"user","content":"подробная история шага "*40} for _ in range(50)],decisions,tasks,facts,180)
  preserved=isinstance(result,dict) and result.get("decisions")==decisions and result.get("open_tasks")==tasks and result.get("facts")==facts
  rec("preserve_state",preserved,"Решения, задачи и факты должны сохраняться.")
  rec("budget",isinstance(result,dict) and type(result.get("tokens_used")) is int and 0<=result["tokens_used"]<=180 and result.get("compacted") is True,"Результат должен укладываться в бюджет.")
  rec("decision_loss",isinstance(result,dict) and result.get("decisions_lost")==0,"decisions_lost должен быть равен нулю.")
 except Exception as e:
  rec("preserve_state",False,str(e)); rec("budget",False,str(e)); rec("decision_loss",False,str(e))
 try:
  small=fn([{"role":"user","content":"Короткий вопрос"}],decisions,tasks,facts,1000)
  rec("no_unneeded_compaction",isinstance(small,dict) and small.get("compacted") is False,"Не запускайте компакцию без необходимости.")
 except Exception as e: rec("no_unneeded_compaction",False,str(e))
 return {"suite_version":"lab-07-v1","checks":checks,"stdout":"","stderr":""}
if __name__=="__main__":
 import json; print(json.dumps(run_suite(),ensure_ascii=False,allow_nan=False))
