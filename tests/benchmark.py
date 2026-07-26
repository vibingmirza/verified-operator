"""
Runs a batch of tasks against the operator and produces aggregate stats:
  - task success rate
  - per-step verification accuracy (how often the agent's own actions
    actually did what it expected)
  - average steps per task, average duration

This is what turns "cool demo" into "here are real numbers." Run this,
then quote the output in your pitch/README instead of vague claims.

Usage:
  python3 benchmark.py tasks.json
tasks.json format:
  [{"task": "...", "start_url": "..."}, ...]
"""
import json
import sys
import time
import os

sys.path.append(os.path.join(os.path.dirname(__file__), "..", "agent"))
from agent_loop import run_task  # noqa: E402


def main(tasks_path: str):
    with open(tasks_path) as f:
        tasks = json.load(f)

    results = []
    for i, t in enumerate(tasks, 1):
        print(f"[{i}/{len(tasks)}] Running: {t['task']}")
        start = time.time()
        try:
            audit = run_task(t["task"], t.get("start_url"))
            duration = time.time() - start
            verified_steps = sum(1 for s in audit.steps if s.verified)
            results.append({
                "task": t["task"],
                "outcome": audit.outcome,
                "steps": len(audit.steps),
                "verified_steps": verified_steps,
                "duration_sec": round(duration, 1),
                "run_id": audit.run_id,
            })
        except Exception as e:
            results.append({"task": t["task"], "outcome": "error", "error": str(e)})

    total = len(results)
    successes = sum(1 for r in results if r.get("outcome") == "success")
    total_steps = sum(r.get("steps", 0) for r in results)
    total_verified = sum(r.get("verified_steps", 0) for r in results)

    summary = {
        "total_tasks": total,
        "successes": successes,
        "success_rate": round(successes / total, 3) if total else 0,
        "step_verification_rate": round(total_verified / total_steps, 3) if total_steps else 0,
        "results": results,
    }

    out_path = f"benchmark_results_{int(time.time())}.json"
    with open(out_path, "w") as f:
        json.dump(summary, f, indent=2)

    print("\n--- Benchmark Summary ---")
    print(f"Success rate: {summary['success_rate'] * 100:.1f}% ({successes}/{total})")
    print(f"Step verification rate: {summary['step_verification_rate'] * 100:.1f}%")
    print(f"Full results: {out_path}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "tasks.json")
