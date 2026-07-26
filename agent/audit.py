"""
Audit trail: the trust layer of the operator.

Every run gets a directory under LOG_DIR/<run_id>/ containing:
  - manifest.json      structured record of every step
  - screenshots/        before/after PNG for every step
  - report.html         human-readable summary for demoing / review

This is what makes the operator "verified" rather than just "an agent
that clicks around and hopes."
"""
import json
import os
import time
import uuid
from dataclasses import dataclass, field, asdict
from typing import Optional

from config import LOG_DIR


@dataclass
class StepRecord:
    step_number: int
    action: dict
    reasoning: Optional[str]
    before_screenshot: Optional[str]
    after_screenshot: Optional[str]
    verified: Optional[bool] = None
    verification_reasoning: Optional[str] = None
    retry_count: int = 0
    timestamp: float = field(default_factory=time.time)


class AuditTrail:
    def __init__(self, task: str, run_id: Optional[str] = None):
        self.task = task
        self.run_id = run_id or f"run_{int(time.time())}_{uuid.uuid4().hex[:6]}"
        self.dir = os.path.join(LOG_DIR, self.run_id)
        self.screenshots_dir = os.path.join(self.dir, "screenshots")
        os.makedirs(self.screenshots_dir, exist_ok=True)
        self.steps: list[StepRecord] = []
        self.started_at = time.time()
        self.finished_at: Optional[float] = None
        self.outcome: Optional[str] = None  # "success" | "failed" | "aborted"
        self.outcome_reason: Optional[str] = None

    def save_screenshot(self, image_bytes: bytes, label: str) -> str:
        filename = f"{label}.png"
        path = os.path.join(self.screenshots_dir, filename)
        with open(path, "wb") as f:
            f.write(image_bytes)
        return os.path.relpath(path, self.dir)

    def record_step(self, step: StepRecord):
        self.steps.append(step)
        self._flush_manifest()

    def finish(self, outcome: str, reason: str = ""):
        self.finished_at = time.time()
        self.outcome = outcome
        self.outcome_reason = reason
        self._flush_manifest()
        self._render_report()

    def _flush_manifest(self):
        manifest = {
            "run_id": self.run_id,
            "task": self.task,
            "started_at": self.started_at,
            "finished_at": self.finished_at,
            "outcome": self.outcome,
            "outcome_reason": self.outcome_reason,
            "steps": [asdict(s) for s in self.steps],
        }
        with open(os.path.join(self.dir, "manifest.json"), "w") as f:
            json.dump(manifest, f, indent=2)

    def _render_report(self):
        total = len(self.steps)
        verified_count = sum(1 for s in self.steps if s.verified)
        failed_count = sum(1 for s in self.steps if s.verified is False)
        duration = (self.finished_at or time.time()) - self.started_at

        rows = []
        for s in self.steps:
            status_color = "#16a34a" if s.verified else ("#dc2626" if s.verified is False else "#9ca3af")
            status_text = "verified" if s.verified else ("failed" if s.verified is False else "unverified")
            rows.append(f"""
            <tr>
              <td>{s.step_number}</td>
              <td><code>{s.action.get('type', '?')}</code></td>
              <td>{s.reasoning or ''}</td>
              <td style="color:{status_color};font-weight:600">{status_text}</td>
              <td>{s.verification_reasoning or ''}</td>
              <td>{s.retry_count}</td>
            </tr>""")

        outcome_color = {"success": "#16a34a", "failed": "#dc2626", "aborted": "#d97706"}.get(self.outcome, "#6b7280")

        html = f"""<!DOCTYPE html>
<html><head><meta charset="utf-8"><title>Audit Report: {self.run_id}</title>
<style>
  body {{ font-family: -apple-system, sans-serif; max-width: 960px; margin: 40px auto; color: #111; }}
  h1 {{ font-size: 20px; }}
  .meta {{ color: #555; margin-bottom: 24px; }}
  .badge {{ display:inline-block; padding: 4px 10px; border-radius: 6px; color: white; background: {outcome_color}; font-weight: 600; }}
  table {{ width: 100%; border-collapse: collapse; font-size: 14px; }}
  th, td {{ text-align: left; padding: 8px 10px; border-bottom: 1px solid #e5e7eb; vertical-align: top; }}
  th {{ background: #f9fafb; }}
  .stats {{ display: flex; gap: 24px; margin: 16px 0; }}
  .stat {{ background: #f9fafb; padding: 12px 16px; border-radius: 8px; }}
  .stat b {{ display:block; font-size: 22px; }}
</style></head>
<body>
  <h1>Audit Report</h1>
  <div class="meta">
    <div><b>Task:</b> {self.task}</div>
    <div><b>Run ID:</b> {self.run_id}</div>
    <div><b>Outcome:</b> <span class="badge">{self.outcome}</span> {self.outcome_reason or ''}</div>
    <div><b>Duration:</b> {duration:.1f}s</div>
  </div>
  <div class="stats">
    <div class="stat"><b>{total}</b>total steps</div>
    <div class="stat"><b>{verified_count}</b>verified</div>
    <div class="stat"><b>{failed_count}</b>failed verification</div>
  </div>
  <table>
    <tr><th>#</th><th>Action</th><th>Reasoning</th><th>Verification</th><th>Verifier notes</th><th>Retries</th></tr>
    {''.join(rows)}
  </table>
</body></html>"""
        with open(os.path.join(self.dir, "report.html"), "w") as f:
            f.write(html)
