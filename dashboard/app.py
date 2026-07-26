"""
Minimal dashboard: type a task, kick off a run in a background thread,
watch the live sandbox screen via the embedded noVNC iframe, and get a
link to the audit report when it finishes.
"""
import os
import sys
import threading
import uuid

from fastapi import FastAPI
from fastapi.responses import HTMLResponse, FileResponse
from pydantic import BaseModel

sys.path.append(os.path.join(os.path.dirname(__file__), "..", "agent"))
from agent_loop import run_task  # noqa: E402
from config import LOG_DIR  # noqa: E402

app = FastAPI(title="Verified Operator Dashboard")

RUNS: dict[str, dict] = {}

NOVNC_URL = os.environ.get("NOVNC_URL", "http://localhost:6080/vnc.html?autoconnect=true&resize=scale")


class RunRequest(BaseModel):
    task: str
    start_url: str | None = None


@app.get("/", response_class=HTMLResponse)
def home():
    return f"""<!DOCTYPE html>
<html><head><meta charset="utf-8"><title>Verified Operator</title>
<style>
  body {{ font-family: -apple-system, sans-serif; margin: 0; background: #0b0d12; color: #e5e7eb; }}
  .wrap {{ display: flex; height: 100vh; }}
  .panel {{ padding: 20px; width: 340px; box-sizing: border-box; border-right: 1px solid #1f2430; }}
  h1 {{ font-size: 16px; margin-bottom: 4px; }}
  .sub {{ color: #8b93a7; font-size: 13px; margin-bottom: 20px; }}
  textarea, input {{ width: 100%; box-sizing: border-box; background: #12151c; border: 1px solid #2a3040;
    color: #e5e7eb; border-radius: 6px; padding: 10px; font-size: 13px; margin-bottom: 10px; }}
  button {{ background: #4f7cff; color: white; border: none; border-radius: 6px; padding: 10px 16px;
    font-size: 13px; cursor: pointer; width: 100%; }}
  button:hover {{ background: #3d63e0; }}
  #status {{ margin-top: 16px; font-size: 13px; color: #8b93a7; white-space: pre-wrap; }}
  iframe {{ flex: 1; border: none; }}
  a {{ color: #7ea2ff; }}
</style></head>
<body>
<div class="wrap">
  <div class="panel">
    <h1>Verified Operator</h1>
    <div class="sub">Give it a task. Watch it work. Get a proof of what happened.</div>
    <input id="start_url" placeholder="Starting URL (optional)" value="https://www.google.com" />
    <textarea id="task" rows="5" placeholder="e.g. Search for 'weather in Lahore' and tell me the top result"></textarea>
    <button onclick="startRun()">Run</button>
    <div id="status"></div>
  </div>
  <iframe src="{NOVNC_URL}"></iframe>
</div>
<script>
async function startRun() {{
  const task = document.getElementById('task').value;
  const start_url = document.getElementById('start_url').value;
  document.getElementById('status').innerText = 'Running... (this can take a minute or two)';
  const res = await fetch('/run', {{
    method: 'POST', headers: {{'Content-Type': 'application/json'}},
    body: JSON.stringify({{task, start_url}})
  }});
  const data = await res.json();
  poll(data.run_id);
}}
async function poll(run_id) {{
  const res = await fetch('/status/' + run_id);
  const data = await res.json();
  if (data.done) {{
    document.getElementById('status').innerHTML =
      'Outcome: <b>' + data.outcome + '</b><br>' + data.reason +
      '<br><a href="/report/' + run_id + '" target="_blank">View full audit report</a>';
  }} else {{
    document.getElementById('status').innerText = 'Running... step ' + data.steps;
    setTimeout(() => poll(run_id), 2000);
  }}
}}
</script>
</body></html>"""


@app.post("/run")
def start_run(req: RunRequest):
    run_id = str(uuid.uuid4())[:8]
    RUNS[run_id] = {"done": False, "outcome": None, "reason": None, "steps": 0, "audit": None}

    def worker():
        audit = run_task(req.task, req.start_url)
        RUNS[run_id]["done"] = True
        RUNS[run_id]["outcome"] = audit.outcome
        RUNS[run_id]["reason"] = audit.outcome_reason
        RUNS[run_id]["audit"] = audit

    threading.Thread(target=worker, daemon=True).start()
    return {"run_id": run_id}


@app.get("/status/{run_id}")
def status(run_id: str):
    r = RUNS.get(run_id)
    if not r:
        return {"done": False, "steps": 0}
    steps = len(r["audit"].steps) if r["audit"] else 0
    return {"done": r["done"], "outcome": r["outcome"], "reason": r["reason"], "steps": steps}


@app.get("/report/{run_id}")
def report(run_id: str):
    r = RUNS.get(run_id)
    if not r or not r["audit"]:
        return HTMLResponse("Report not ready yet.")
    return FileResponse(os.path.join(r["audit"].dir, "report.html"))
