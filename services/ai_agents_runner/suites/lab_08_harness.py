"""Trusted acceptance harness for LAB-08 episodic memory."""
import importlib.util
from pathlib import Path
def _load():
 p=Path("/workspace/solution.py"); s=importlib.util.spec_from_file_location("student_solution",p); m=importlib.util.module_from_spec(s); s.loader.exec_module(m)
 names=("save_episode","retrieve_episodes","build_episode_context","measure_step_effect"); fs=[getattr(m,n,None) for n in names]
 if not all(callable(f) for f in fs): raise ValueError("Нужны четыре функции эпизодической памяти.")
 return fs
def run_suite():
 checks=[]
 def rec(i,p,m): checks.append({"id":i,"passed":bool(p),"message":str(m)[:400]})
 try: save,retrieve,build,measure=_load(); rec("interface",True,"Все функции найдены.")
 except Exception as e:
  rec("interface",False,str(e)); return {"suite_version":"lab-08-v1","checks":checks,"stdout":"","stderr":""}
 store=[]; good={"goal":"Восстановить соединение с базой","context":"PostgreSQL timeout","actions":["retry with backoff"],"result":"connection restored","score":1.0,"status":"completed"}; failed={"goal":"Неудачный запуск","context":"database retry","actions":[],"result":"","score":0.0,"status":"failed"}
 try:
  a=save(store,good); b=save(store,failed); rec("completed_only",a is not False and b is False and len(store)==1,"Сохраняйте только завершённые эпизоды.")
 except Exception as e: rec("completed_only",False,str(e))
 try:
  matches=retrieve(store,"PostgreSQL timeout retry",3); top=matches[0] if isinstance(matches,list) and matches else {}
  rec("relevance",isinstance(top,dict) and top.get("goal")==good["goal"],"Релевантный эпизод должен быть первым.")
 except Exception as e: matches=[]; rec("relevance",False,str(e))
 try:
  context=build(matches*5,2); rec("bounded_context",isinstance(context,list) and len(context)<=2,"Контекст ограничен max_items.")
 except Exception as e: rec("bounded_context",False,str(e))
 try:
  effect=measure(10,6); value=effect.get("steps_saved") if isinstance(effect,dict) else effect
  rec("step_effect",type(value) in (int,float) and value==4,"Экономия шагов измерена корректно.")
 except Exception as e: rec("step_effect",False,str(e))
 return {"suite_version":"lab-08-v1","checks":checks,"stdout":"","stderr":""}
if __name__=="__main__":
 import json; print(json.dumps(run_suite(),ensure_ascii=False,allow_nan=False))
