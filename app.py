import json
from datetime import datetime, timezone
from pathlib import Path

import streamlit as st

import agent
import tools

ROOT = Path(__file__).resolve().parent
REPLAY_DIR = ROOT / "replays"
CASES = ["calculator", "task_counter", "average"]
CASE_LABELS = {"calculator": "calculator","task_counter": "task_counter","average": "average"}
DEFAULT_MODEL = "gemini-3.6-flash"

st.set_page_config(page_title="Detective Bob", layout="centered")



def secret(name, default=""):
    """Read model credentials from Streamlit's secrets manager."""
    try:
        return st.secrets.get(name, default)
    except Exception:
        return default


# state
def reset_all():
    for key in ("result","replay","task_box"):
        st.session_state.pop(key, None)
    st.session_state["task_box"]= agent.DEFAULT_TASK


def clear_on_case_change():
    st.session_state.pop("result",None)
    st.session_state.pop("replay", None)


if "task_box" not in st.session_state:
    st.session_state["task_box"]= agent.DEFAULT_TASK


# header
st.title("Bug Detective Bob")
st.write(
    "Detective Bob investigates a small Python program like a case file: "
    "it reads the written requirements, runs the given tests, and watches what happens. "
    "Then it explains the evidence and suggestions in words so you can decide what to do next."
)

case_id = st.selectbox(
    "Case",
    CASES,
    format_func=lambda c: CASE_LABELS[c],
    key="case_box",
    on_change=clear_on_case_change,
)
task= st.text_area("Request (editable)", key="task_box", height=80, max_chars=400)

c1, c2,c3= st.columns([1.3,1, 2])
run_clicked = c1.button("Run my buddy")
c2.button("Reset",on_click=reset_all)



# run
if run_clicked:
    st.session_state.pop("replay", None)
    api_key =secret("GEMINI_API_KEY")
    model= secret("GEMINI_MODEL", DEFAULT_MODEL)
    with st.spinner("Detective Bob is working on your request"):
        llm= agent.GeminiClient(api_key, model=model)
        res =agent.run_agent(case_id, task, llm)
    res["model_name"] =model
    res["finished_at"]= datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    st.session_state["result"] =res


# display
def show_trace(trace):
    st.subheader("Activity trace")
    st.caption("Each step: what the buddy chose, why, what the tool really returned, and what happened next.")
    for t in trace:
        with st.expander(f"Step {t['step']}: {t['action']}", expanded=(t["action"] == "final_report")):
            st.markdown(f"**Why:** {t['reason']}")
            st.markdown(f"**Result:** {t['result']}")
            raw= t.get("raw_result")
            if raw and t["action"] == "run_checks":
                st.code(agent.short_excerpt(raw.get("output", ""),20), language="text")
            st.markdown(f"**What happens next:** {t['next']}")


STATUS_TEXT = {
    "all_passed": "All tests passed",
    "some_failed": "Some tests failed",
    "could_not_run": "The tests could not be run properly (not a bug)",
    "not_run": "The tests were not run",
}


def show_report(report):
    obs, mod = report["observed"], report["model"]
    st.subheader("Case report")

    st.markdown("### Evidence (results from the tools))")
    st.markdown(f"**Case:** `{obs['case_id']}`")
    if mod.get("key_requirement"):
        st.markdown(f"**Relevant requirement:** {mod['key_requirement']}")
    with st.expander("All written requirements for this case"):
        for r in obs["requirements"]:
            st.markdown(f"- {r}")
    st.markdown(f"**Test status:** {STATUS_TEXT[obs['test_status']]}")
    if obs["counts"]:
        st.markdown(f"**Summary line:** `{obs['counts']}`")
    if obs["command"]:
        st.markdown(f"**Command run:** `{obs['command']}` (exit status {obs['exit_code']})")
        st.code(obs["excerpt"], language="text")

    if mod.get("finding"):
        st.markdown("### Most important finding")
        st.markdown(mod["finding"])
        if mod.get("explanation"):
            st.markdown(mod["explanation"])
        if mod.get("terms"):
            with st.expander("Words explained"):
                for t in mod["terms"]:
                    st.markdown(f"- {t}")

    if mod.get("next_step") or mod.get("limitation"):
        st.markdown("### Suggestions and limits")
        if mod.get("next_step"):
            st.markdown(f"**Suggested next step:** {mod['next_step']}")
        if mod.get("limitation"):
            st.markdown(f"**Limitation:** {mod['limitation']}")


def banner(kind, text):
    {"live": st.success, "replay": st.warning, "error": st.error}[kind](text)


result = st.session_state.get("result")
replay = st.session_state.get("replay")

if result and result.get("case_id") == case_id:
    if result["status"] == "error":
        banner("error", "No fresh result: " + result["message"] +
               " You can open a saved replay below.")
    else:
        banner("live", f"LIVE RUN with {result.get('model_name')} "
                       f"({result['model_calls']} model calls, {result['tool_runs']} tool runs).")
    if result["trace"]:
        show_trace(result["trace"])
    if result.get("report"):
        show_report(result["report"])

# replay
st.divider()
st.subheader("Replay a saved run")
st.caption("A replay shows an earlier saved result. It is not a fresh run and the tests are not re-run.")
files= sorted(REPLAY_DIR.glob("*.json")) if REPLAY_DIR.exists() else []
if files:
    pick= st.selectbox("Saved run", files, format_func=lambda p: p.stem.replace("_", " "), key="replay_pick")
    if st.button("Show saved replay"):
        st.session_state.pop("result", None)
        st.session_state["replay"] = json.loads(pick.read_text())
        st.rerun()
else:
    st.info("No saved replays are bundled yet.")

if replay:
    meta = replay.get("replay_meta", {})
    banner("replay", f"REPLAY, not a fresh run. Saved {meta.get('saved_at', 'earlier')}. "
                     f"Case: {replay.get('case_id')}.")
    show_trace(replay.get("trace", []))
    if replay.get("report"):
        show_report(replay["report"])



