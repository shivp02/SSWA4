import json
import sys
import tomllib
from datetime import datetime, timezone
from pathlib import Path

import agent

if len(sys.argv) > 1:
    case= sys.argv[1]
else:
    case ="calculator"

if "--live" not in sys.argv:
    sys.exit("This script only records live runs now. Pass --live, e.g.\n"
              "  python make_replay.py calculator --live")

secrets_path=Path(__file__).parent / ".streamlit" / "secrets.toml"
if not secrets_path.exists():
    sys.exit(f"No {secrets_path} found. Add GEMINI_API_KEY there before running --live.")
secrets =tomllib.loads(secrets_path.read_text())
api_key= secrets.get("GEMINI_API_KEY", "")
model=secrets.get("GEMINI_MODEL", "gemini-3.6-flash")
if not api_key:
    sys.exit("No GEMINI_API_KEY found in .streamlit/secrets.toml.")
llm =agent.GeminiClient(api_key, model=model)

result =agent.run_agent(case, agent.DEFAULT_TASK, llm)
result["replay_meta"] = {
    "source": "live_model",
    "model": model,
    "saved_at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
}
out =Path(__file__).parent / "replays" / f"{case}.json"
out.parent.mkdir(exist_ok=True)
out.write_text(json.dumps(result, indent=2))
print("status:", result["status"], "| saved to", out)