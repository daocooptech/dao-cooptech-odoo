"""Trusted acceptance harness for LAB-09 document indexing and retrieval."""
import importlib.util
from pathlib import Path
def _load():
 p=Path("/workspace/solution.py"); s=importlib.util.spec_from_file_location("student_solution",p); m=importlib.util.module_from_spec(s); s.loader.exec_module(m)
 fs=[getattr(m,n,None) for n in ("build_index","search_index","recall_at_k")]
 if not all(callable(f) for f in fs): raise ValueError("Нужны build_index, search_index и recall_at_k.")
 return fs
def run_suite():
 checks=[]
 def rec(i,p,m): checks.append({"id":i,"passed":bool(p),"message":str(m)[:400]})
 try: build,search,recall=_load(); rec("interface",True,"Все функции поиска найдены.")
 except Exception as e:
  rec("interface",False,str(e)); return {"suite_version":"lab-09-v1","checks":checks,"stdout":"","stderr":""}
 docs=[{"id":"doc-1","text":"PostgreSQL connection timeout retry exponential backoff"},{"id":"doc-2","text":"Vector search index chunk metadata source links"},{"id":"doc-3","text":"Gardening and seasonal flowers"},{"id":"doc-4","text":"PostgreSQL retry policy and database recovery"}]
 try:
  idx=build(docs); idx2=build(docs)
  rec("repeatable",isinstance(idx,list) and idx==idx2 and len(idx)>0,"Индекс должен строиться повторяемо.")
  rec("provenance",isinstance(idx,list) and all(isinstance(x,dict) and x.get("id") and x.get("source_id") in {d["id"] for d in docs} for x in idx),"Каждый фрагмент должен хранить ссылку на исходный документ.")
  results=search(idx,"PostgreSQL retry",30); relevant={"doc-1","doc-4"}; score=recall(results,relevant,30)
  rec("recall",type(score) in (int,float) and score>0.90,"Recall@30 должен превышать 0.90 на контрольном запросе.")
  reduced=build([d for d in docs if d["id"]!="doc-1"]); reduced_score=recall(search(reduced,"PostgreSQL retry",30),relevant,30)
  rec("deletion_effect",type(reduced_score) in (int,float) and reduced_score<score,"Удаление релевантного документа должно ухудшать recall.")
 except Exception as e:
  for i in ("repeatable","provenance","recall","deletion_effect"): rec(i,False,type(e).__name__+": "+str(e))
 return {"suite_version":"lab-09-v1","checks":checks,"stdout":"","stderr":""}
if __name__=="__main__":
 import json; print(json.dumps(run_suite(),ensure_ascii=False,allow_nan=False))
