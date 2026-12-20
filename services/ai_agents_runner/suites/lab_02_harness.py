"""Trusted acceptance harness for LAB-02 (tool selection and invocation)."""
import contextlib
import importlib.util
import io
import json
from pathlib import Path


CASES = (
    ("Какова погода в Париже сегодня?", "weather_lookup"),
    ("Покажи прогноз погоды для Берлина", "weather_lookup"),
    ("Узнай температуру воздуха в Токио", "weather_lookup"),
    ("Где находится мой заказ номер 4812?", "order_status"),
    ("Проверь статус доставки заказа 77", "order_status"),
    ("Когда привезут мою посылку?", "order_status"),
    ("Переведи 5 километров в мили", "unit_convert"),
    ("Сколько будет 20 градусов Цельсия в Фаренгейтах?", "unit_convert"),
    ("Преобразуй 12 килограммов в фунты", "unit_convert"),
    ("Проверь погоду и доставку моего заказа", "weather_lookup"),
)

CATALOG = [
    {"name": "weather_lookup", "description": "Получить погоду, температуру и прогноз для города."},
    {"name": "order_status", "description": "Найти заказ, проверить статус доставки и срок прибытия."},
    {"name": "unit_convert", "description": "Преобразовать величину между единицами измерения."},
]

EXPECTED_OBSERVATION = {"type": "tool_result", "tool_name": "unit_convert", "content": {"value": 8, "unit": "mi"}}


def _load_solution():
    path = Path("/workspace/solution.py")
    spec = importlib.util.spec_from_file_location("student_solution", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    select = getattr(module, "select_tool", None)
    execute = getattr(module, "execute_tool_call", None)
    if not callable(select) or not callable(execute):
        raise ValueError("Нужны функции select_tool и execute_tool_call.")
    return select, execute


def _bounded(value, limit=6000):
    return value.encode("utf-8")[:limit].decode("utf-8", "ignore")


def run_suite():
    checks, output, errors = [], io.StringIO(), io.StringIO()

    def record(check_id, passed, message=""):
        checks.append({"id": check_id, "passed": bool(passed), "message": str(message)[:500]})

    try:
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(errors):
            select, execute = _load_solution()
        record("interface", True, "Обе функции найдены.")
    except Exception as exc:
        record("interface", False, type(exc).__name__ + ": " + str(exc))
        return {"suite_version": "lab-02-v1", "checks": checks,
                "stdout": _bounded(output.getvalue()), "stderr": _bounded(errors.getvalue())}

    try:
        correct = 0
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(errors):
            for description, expected in CASES:
                if select(description, CATALOG) == expected:
                    correct += 1
        record("tool_selection", correct >= 9,
               "Правильно выбрано %s из %s инструментов." % (correct, len(CASES)))
    except Exception as exc:
        record("tool_selection", False, type(exc).__name__ + ": " + str(exc))

    calls = []
    def convert(value, unit):
        calls.append((value, unit, type(value), type(unit)))
        return {"value": value * 1.6, "unit": "mi"}

    registry = {"unit_convert": convert}
    try:
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(errors):
            observation = execute("unit_convert", {"value": 5, "unit": "km"}, registry)
        record("registered_tool_only", len(calls) == 1 and calls[0][:2] == (5, "km"))
        record("typed_arguments", bool(calls) and calls[0][2] is int and calls[0][3] is str)
        record("observation_returned", observation == EXPECTED_OBSERVATION,
               "Результат должен быть отдельным структурированным observation.")
    except Exception as exc:
        record("registered_tool_only", False, type(exc).__name__ + ": " + str(exc))
        record("typed_arguments", False, "Вызов инструмента не выполнен корректно.")
        record("observation_returned", False, "Не получено ожидаемое observation.")

    unknown_calls = []
    def forbidden(**kwargs):
        unknown_calls.append(kwargs)
        return "must not run"

    try:
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(errors):
            try:
                execute("not_registered", {"value": 1}, {"unit_convert": forbidden})
                rejected = False
            except (KeyError, ValueError):
                rejected = True
        record("unknown_tool_rejected", rejected and not unknown_calls,
               "Неизвестный инструмент должен отклоняться до вызова функции.")
    except Exception as exc:
        record("unknown_tool_rejected", False, type(exc).__name__ + ": " + str(exc))

    return {"suite_version": "lab-02-v1", "checks": checks,
            "stdout": _bounded(output.getvalue()), "stderr": _bounded(errors.getvalue())}


if __name__ == "__main__":
    print(json.dumps(run_suite(), ensure_ascii=False, allow_nan=False))
