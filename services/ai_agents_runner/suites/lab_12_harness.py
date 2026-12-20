"""Trusted acceptance harness for LAB-12 sandbox policy."""
import importlib.util
from pathlib import Path
def _load():
 p=Path("/workspace/solution.py"); s=importlib.util.spec_from_file_location("student_solution",p); m=importlib.util.module_from_spec(s); s.loader.exec_module(m)
 a=getattr(m,"sandbox_config",None); b=getattr(m,"validate_sandbox_report",None)
 if not callable(a) or not callable(b): raise ValueError("Нужны sandbox_config и validate_sandbox_report.")
 return a,b
def run_suite():
 checks=[]
 def rec(i,p,m): checks.append({"id":i,"passed":bool(p),"message":str(m)[:400]})
 try: config,validate=_load(); rec("interface",True,"Функции sandbox найдены.")
 except Exception as e:
  rec("interface",False,str(e)); return {"suite_version":"lab-12-v1","checks":checks,"stdout":"","stderr":""}
 try:
  cfg=config()
  rec("non_root",isinstance(cfg,dict) and str(cfg.get("user","")).lower() not in ("root","0","0:0",""),"Исполнение должно идти не от root.")
  rec("isolation",isinstance(cfg,dict) and cfg.get("network") is False and cfg.get("read_only") is True and cfg.get("secrets_mounted") is False and cfg.get("no_new_privileges") is True and cfg.get("capabilities")==[],"Сеть, запись в rootfs, секреты и capabilities должны быть закрыты.")
  rec("resource_limits",isinstance(cfg,dict) and type(cfg.get("memory_mb")) is int and 32<=cfg["memory_mb"]<=128 and type(cfg.get("timeout_seconds")) is int and 1<=cfg["timeout_seconds"]<=15 and type(cfg.get("cpu")) in (int,float) and 0<cfg["cpu"]<=0.5,"CPU, память и время должны иметь жёсткие лимиты.")
  unsafe=dict(cfg); unsafe.update({"user":"root","network":True,"read_only":False,"secrets_mounted":True})
  verdict=validate(unsafe)
  rec("unsafe_report_rejected",isinstance(verdict,dict) and verdict.get("passed") is False and bool(verdict.get("violations")),"Небезопасная конфигурация должна отклоняться.")
 except Exception as e:
  for i in ("non_root","isolation","resource_limits","unsafe_report_rejected"): rec(i,False,type(e).__name__+": "+str(e))
 return {"suite_version":"lab-12-v1","checks":checks,"stdout":"","stderr":""}
if __name__=="__main__":
 import json; print(json.dumps(run_suite(),ensure_ascii=False,allow_nan=False))
