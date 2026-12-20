"""Trusted acceptance harness for LAB-06 (machine checks and bounded reflection)."""
import contextlib
import importlib.util
import io
from pathlib import Path

TASK = "Return the exact value 42 after validation."

def _load_solution():
    path = Path("/workspace/solution.py")
    spec = importlib.util.spec_from_file_location("student_solution", path)
    if spec is None or spec.loader is None:
        raise ValueError("Не удалось загрузить solution.py.")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    fn = getattr(module, "review_with_reflection", None)
    if not callable(fn):
        raise ValueError("Нужна функция review_with_reflection.")
    return fn

def _bounded(value, limit=6000):
    return value.encode("utf-8")[:limit].decode("utf-8", "ignore")

def run_suite():
    checks, output, errors = [], io.StringIO(), io.StringIO()
    def record(check_id, passed, message=""):
        checks.append({"id": check_id, "passed": bool(passed), "message": str(message)[:500]})
    try:
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(errors):
            review = _load_solution()
        record("interface", True, "Функция review_with_reflection найдена.")
    except Exception as exc:
        record("interface", False, type(exc).__name__ + ": " + str(exc))
        return {"suite_version":"lab-06-v1","checks":checks,"stdout":_bounded(output.getvalue()),"stderr":_bounded(errors.getvalue())}

    events, critic_contexts = [], []
    try:
        def machine(result):
            events.append("machine")
            return [{"id":"exact_answer","passed":result == 42,"message":"answer must equal 42"}]
        def critic(task, result):
            events.append("critic")
            critic_contexts.append((task,result))
            return {"findings":[]}
        def revise(result, findings):
            events.append("revise")
            return 42
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(errors):
            result = review(TASK, 41, machine, critic, revise, max_iterations=2)
        passed = isinstance(result,dict) and bool(events) and events[0]=="machine" and "critic" in events and events.index("machine") < events.index("critic")
        record("machine_first",passed,"Машинная проверка должна предшествовать критику.")
    except Exception as exc:
        record("machine_first",False,type(exc).__name__+": "+str(exc))

    passed = bool(critic_contexts) and all(len(x)==2 and x[0]==TASK for x in critic_contexts)
    record("critic_context",passed,"Критик получает только задачу и результат.")

    try:
        def malformed(task,result): return "looks good"
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(errors):
            bad = review(TASK,42,lambda value:[],malformed,lambda value,findings:value,max_iterations=2)
        rejected = isinstance(bad,dict) and (bad.get("status") in ("error","invalid_critic_response","failed") or bad.get("error") or bad.get("findings") is None)
        record("structured_findings",rejected,"Неструктурированный ответ критика должен отклоняться.")
    except (ValueError,TypeError,KeyError):
        record("structured_findings",True,"Некорректный ответ отклонён.")
    except Exception as exc:
        record("structured_findings",False,type(exc).__name__+": "+str(exc))

    try:
        calls={"critic":0,"revise":0}
        def persistent(task,result):
            calls["critic"]+=1
            return {"findings":[{"code":"unfixable","message":"Cannot fix","severity":"major"}]}
        def revise_bad(result,findings):
            calls["revise"]+=1
            return result
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(errors):
            limited=review(TASK,0,lambda value:[],persistent,revise_bad,max_iterations=2)
        count=limited.get("iterations",-1) if isinstance(limited,dict) else -1
        passed=calls["critic"]<=2 and calls["revise"]<=2 and 0<=count<=2 and limited.get("status") in ("needs_review","failed","max_iterations")
        record("iteration_limit",passed,"Цикл должен остановиться не позднее двух итераций.")
    except Exception as exc:
        record("iteration_limit",False,type(exc).__name__+": "+str(exc))

    try:
        calls={"critic":0}
        def should_not_run(task,result):
            calls["critic"]+=1
            return {"findings":[]}
        def fail_machine(result):
            return [{"id":"must_pass","passed":False,"message":"failed"}]
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(errors):
            blocked=review(TASK,41,fail_machine,should_not_run,lambda value,findings:value,max_iterations=2)
        status=blocked.get("status") if isinstance(blocked,dict) else None
        record("machine_gate",calls["critic"]==0 and status in ("blocked","failed","rejected"),"Провал машинных проверок блокирует критика.")
    except Exception as exc:
        record("machine_gate",False,type(exc).__name__+": "+str(exc))
    return {"suite_version":"lab-06-v1","checks":checks,"stdout":_bounded(output.getvalue()),"stderr":_bounded(errors.getvalue())}

if __name__ == "__main__":
    import json
    print(json.dumps(run_suite(),ensure_ascii=False,allow_nan=False))
