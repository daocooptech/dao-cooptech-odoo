"""Trusted acceptance harness for LAB-11 reranking and citation validation."""
import importlib.util
from pathlib import Path
def _load():
 p=Path("/workspace/solution.py"); s=importlib.util.spec_from_file_location("student_solution",p); m=importlib.util.module_from_spec(s); s.loader.exec_module(m)
 fs=[getattr(m,n,None) for n in ("rerank_results","validate_citations")]
 if not all(callable(f) for f in fs): raise ValueError("Нужны rerank_results и validate_citations.")
 return fs
def run_suite():
 checks=[]
 def rec(i,p,m): checks.append({"id":i,"passed":bool(p),"message":str(m)[:400]})
 try: rerank,validate=_load(); rec("interface",True,"Обе функции найдены.")
 except Exception as e:
  rec("interface",False,str(e)); return {"suite_version":"lab-11-v1","checks":checks,"stdout":"","stderr":""}
 chunks=[{"id":"weak","source_id":"doc-2","text":"Gardening and flowers."},{"id":"strong","source_id":"doc-1","text":"PostgreSQL retries use exponential backoff after a connection timeout."},{"id":"mid","source_id":"doc-3","text":"Database connection troubleshooting."}]
 try:
  ranked=rerank("PostgreSQL retry connection timeout",chunks)
  rec("ranking",isinstance(ranked,list) and bool(ranked) and ranked[0].get("id")=="strong","Реранкер должен поднять наиболее релевантный фрагмент.")
  rec("provenance",isinstance(ranked,list) and all(x.get("source_id") for x in ranked),"Реранкер не должен терять source_id.")
  good=validate("Use exponential backoff after timeout [doc-1].",chunks)
  bad=validate("Use exponential backoff after timeout.",chunks)
  rec("citation_required",isinstance(good,dict) and good.get("valid") is True and isinstance(bad,dict) and bad.get("valid") is False,"Утверждение без цитаты должно отклоняться.")
  invalid=validate("The database is always available [missing-doc].",chunks)
  rec("citation_source",isinstance(invalid,dict) and invalid.get("valid") is False,"Ссылка на неизвестный источник должна отклоняться.")
 except Exception as e:
  for i in ("ranking","provenance","citation_required","citation_source"): rec(i,False,type(e).__name__+": "+str(e))
 return {"suite_version":"lab-11-v1","checks":checks,"stdout":"","stderr":""}
if __name__=="__main__":
 import json; print(json.dumps(run_suite(),ensure_ascii=False,allow_nan=False))
