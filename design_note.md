# Design note: Detective Bob

**Buddy:** A software bug detective named Bob who is a friendly, encouraging and playful detective
**Identity:** Bug Detective
**Intended user:** a beginner who needs help undersanding bugs in their code

**Purpose:** Bob reads the written requirements, runs the tests, and explains what the real results mean. Bob separates evidence from suggestions and leaves decisions to the developer.

**Tools:** `inspect_case(case_id)` returns requirements, source and test code. `run_checks(case_id)` returns the real pytest command, exit code and output.

**Workflow**
1. The learner picks a program and makes a request. The app sends the model the task, case ID, prompt and tool descriptions.
2. The model replies with one JSON action and the app validates the action and the case ID.
3. The app runs the real tool and sends the result back to the model.
4. The model asks for the next tool, or sends `final_report` once it has both inspection and test evidence.
5. The app builds a summary report. The "observed" section comes straight from tool output. The model supplies the explanation, next step and limitation.

**Limits:** Should use at most 4 tool runs and 5 model calls per run. The app rejects early conclusions, wrong case IDs, malformed replies, and any report whose finding type contradicts the real exit status.

**Personality vs facts:** the prompt lets Bob change tone and vocabulary only. The test status, excerpt and requirements shown to the learner come from the tools, not from the model.
