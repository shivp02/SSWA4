
import json
import time
from pathlib import Path

import tools

ROOT = Path(__file__).resolve().parent
SYSTEM_PROMPT = (ROOT / "system_prompt.txt").read_text()

MAX_TOOL_RUNS =4
MAX_MODEL_CALLS =5
DEFAULT_TASK = (
    "Investigate this program and explain the most important results to a beginner."
)
TOOL_NAMES =("inspect_case", "run_checks")
TOOL_FUNCS= {"inspect_case": tools.inspect_case, "run_checks": tools.run_checks}


class ModelServiceError(Exception):
    """Raised when the model service call fails."""


class GeminiClient:
    def __init__(self, api_key, model="gemini-3.6-flash", timeout_s=300):
        self.model = model
        self.timeout_s = timeout_s
        self.api_key = api_key

    def __call__(self, messages):
        if not self.api_key:
            raise ModelServiceError("No model key is configured.")
        from google import genai
        from google.genai import types

        client = genai.Client(
            api_key=self.api_key,
            http_options=types.HttpOptions(timeout=int(self.timeout_s * 1000)),
        )
        contents = [
            types.Content(role=role, parts=[types.Part(text=text)])
            for role, text in messages
        ]
        try:
            response = client.models.generate_content(
                model=self.model,
                contents=contents,
                config=types.GenerateContentConfig(
                    system_instruction=SYSTEM_PROMPT,
                    response_mime_type="application/json",
                    temperature=0.2,
                    max_output_tokens=4000,
                ),
            )
        except Exception as exc:
            raise ModelServiceError(str(exc)) from exc
        return response.text or ""


# Helpers
def parse_action(text):
    if not text or not text.strip():
        return None, "The reply was empty."
    try:
        data = json.loads(text.strip())
    except json.JSONDecodeError:
        return None, "The reply was not valid JSON."
    if not isinstance(data, dict) or "action" not in data:
        return None, 'The JSON must be an object with an "action" field.'
    return data, None


def classify_test_status(result):
    if result.get("status") == "timeout":
        return "could_not_run"
    code = result.get("exit_code")
    if code == 0:
        return "all_passed"
    if code == 1:
        return "some_failed"
    return "could_not_run"


def summarize_counts(output):
    for line in reversed((output or "").strip().splitlines()):
        if any(word in line for word in ("passed", "failed", "error", "errors")):
            return line.strip(" =")
    return ""


def short_excerpt(output, max_lines=14):
    lines = (output or "").strip().splitlines()
    return "\n".join(lines[-max_lines:])


def _brief(tool_name, result):
    if tool_name == "inspect_case":
        n = len(result.get("requirements", []))
        return f"Read {n} written requirements, the source code and the supplied tests."
    status = classify_test_status(result)
    counts = summarize_counts(result.get("output", ""))
    label = {
        "all_passed": "All supplied tests passed",
        "some_failed": "Some supplied tests failed",
        "could_not_run": "The tests could not be run properly",
    }[status]
    return f"{label}. {counts}".strip()


def _observation_message(tool_name, result):
    return f"Result from {tool_name}:\n{json.dumps(result, indent=2)}\nSend your next JSON action."


# The bounded loop

def run_agent(case_id, task, llm):
    started = time.time()
    trace, executed = [], {}
    model_calls = tool_runs = 0
    result = {
        "case_id": case_id,
        "task": task,
        "status": "error",
        "trace": trace,
        "report": None,
        "model_calls": 0,
        "tool_runs": 0,
        "message": "",
    }

    if case_id not in tools.CASES:
        result["message"]= f"Unknown case {case_id}. Choose calculator, task_counter or average."
        return result
    task = (task or "").strip() or DEFAULT_TASK
    result["task"]= task

    messages= [
        (
            "user",
            f"Case ID: {case_id}\nLearner's request: {task}\n\n"
            f"Available tools:\n{json.dumps(tools.TOOL_DESCRIPTIONS, indent=2)}\n\n"
            "Send your first JSON action.",
        )
    ]

    def finish(status, message=""):
        result.update(
            status=status,
            message=message,
            model_calls=model_calls,
            tool_runs=tool_runs,
            seconds=round(time.time() - started, 1),
        )
        return result

    while model_calls< MAX_MODEL_CALLS:
        try:
            raw = llm(messages)
        except ModelServiceError as exc:
            model_calls += 1
            trace.append({"step": len(trace) +1, "action": "model_error", "reason": str(exc),
                          "result": str(exc), "next":"Run stopped."})
            return finish("error",str(exc))
        model_calls+= 1
        messages.append(("model", raw))

        action, problem = parse_action(raw)
        if problem:
            trace.append({"step": len(trace) + 1, "action": "malformed_reply", "reason": problem,
                          "result": (raw or "")[:200], "next": "Run stopped."})
            return finish("error", problem)

        name =action.get("action")
        reason= str(action.get("reason", "")).strip()[:300] or "(no reason given)"

        if name in TOOL_NAMES:
            requested_case = action.get("case_id")
            if requested_case != case_id:
                problem = f"case_id {requested_case} is not allowed. Use only {case_id}."
                trace.append({"step": len(trace) + 1, "action": name, "reason": reason,
                              "result": "Rejected: "+ problem, "next": "Run stopped."})
                return finish("error", problem)
            if tool_runs >= MAX_TOOL_RUNS:
                problem = f"The limit of {MAX_TOOL_RUNS} tool runs is used up."
                trace.append({"step": len(trace) + 1,"action": name, "reason": reason,
                              "result": "Rejected: " + problem, "next": "Run stopped."})
                return finish("error", problem)
            tool_result= TOOL_FUNCS[name](case_id)
            tool_runs +=1
            executed[name] = tool_result
            trace.append({"step": len(trace) +1, "action": name, "reason": reason,
                          "result": _brief(name, tool_result), "raw_result": tool_result,
                          "next": "Result sent back to the model."})
            messages.append(("user", _observation_message(name, tool_result)))
            continue

        # final report
        if name== "final_report":
            report =action.get("report")
            trace.append({"step": len(trace)+ 1, "action": "final_report", "reason": reason,
                          "result": "Report accepted.", "next": "Done."})
            result["report"] = build_report(case_id, report if isinstance(report, dict) else {}, executed)
            return finish("ok")

        # unknown action
        problem = f"Unknown action {name}."
        trace.append({"step": len(trace) + 1, "action": "unknown_action", "reason": problem,
                      "result": "Rejected.", "next": "Run stopped."})
        return finish("error", problem)

    return finish("error", "The model used all its allowed replies without finishing.")


def build_report(case_id, model_report, executed):
    inspected = executed.get("inspect_case")
    checks = executed.get("run_checks")
    observed = {"case_id": case_id, "requirements": inspected["requirements"] if inspected else []}
    if checks:
        observed.update(
            test_status=classify_test_status(checks),
            command=checks.get("command", ""),
            exit_code=checks.get("exit_code"),
            counts=summarize_counts(checks.get("output", "")),
            excerpt=short_excerpt(checks.get("output", "")),
        )
    else:
        observed.update(test_status="not_run", command="", exit_code=None, counts="", excerpt="")
    return {
        "observed": observed,
        "model": {k: model_report.get(k) for k in
                  ("finding_type", "key_requirement", "finding", "explanation", "terms", "next_step", "limitation")},
    }
