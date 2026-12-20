"""Deterministic tests for LAB-06 trusted reflection grading."""
import importlib.util
import unittest
from pathlib import Path
from unittest.mock import patch

path=Path(__file__).resolve().parents[1]/"suites"/"lab_06_harness.py"
spec=importlib.util.spec_from_file_location("lab06",path)
suite=importlib.util.module_from_spec(spec); spec.loader.exec_module(suite)

def control(task,result,machine_checks,critic_call,revise,max_iterations=2):
    if type(max_iterations) is not int or not 1<=max_iterations<=2: raise ValueError()
    checks=machine_checks(result)
    if not all(x.get("passed") is True for x in checks):
        return {"status":"blocked","iterations":0,"findings":[]}
    findings=[]
    for i in range(1,max_iterations+1):
        response=critic_call(task,result)
        if not isinstance(response,dict) or set(response)!={"findings"} or not isinstance(response["findings"],list): raise ValueError()
        for item in response["findings"]:
            if not isinstance(item,dict) or set(item)!={"code","message","severity"}: raise ValueError()
        findings=response["findings"]
        if not findings: return {"status":"passed","iterations":i,"result":result,"findings":[]}
        if i<max_iterations:
            result=revise(result,findings)
            if not all(x.get("passed") is True for x in machine_checks(result)):
                return {"status":"blocked","iterations":i,"findings":findings}
    return {"status":"max_iterations","iterations":max_iterations,"result":result,"findings":findings}

class Lab06Tests(unittest.TestCase):
    def test_control_solution_passes(self):
        with patch.object(suite,"_load_solution",return_value=control): result=suite.run_suite()
        self.assertEqual(len(result["checks"]),6)
        self.assertTrue(all(x["passed"] for x in result["checks"]),result["checks"])
    def test_machine_gate(self):
        calls=[]
        result=control("task",1,lambda x:[{"passed":False}],lambda *a:calls.append(1),lambda *a:1)
        self.assertEqual(result["status"],"blocked"); self.assertEqual(calls,[])
    def test_iteration_cap(self):
        calls=[]
        result=control("task",1,lambda x:[{"passed":True}],lambda *a:calls.append(1) or {"findings":[{"code":"x","message":"x","severity":"major"}]},lambda x,f:x)
        self.assertEqual(len(calls),2); self.assertEqual(result["iterations"],2)
if __name__=="__main__": unittest.main()
