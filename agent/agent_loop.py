"""
The operator: drives the screenshot -> reason -> act -> verify loop.

Flow per step:
  1. Claude (with the computer-use tool) is given the latest screenshot
     and decides on the next action, along with a short stated reasoning.
  2. The action is executed in the sandbox.
  3. A fresh screenshot is taken.
  4. A SEPARATE verifier call checks whether the stated reasoning's
     expected effect actually happened, comparing before/after screenshots.
  5. Everything is written to the audit trail, verified or not.
  6. The after-screenshot + a verification note is fed back to Claude so
     it can self-correct if something silently failed.

The loop ends when Claude calls the `task_complete` tool, or after
MAX_STEPS_PER_TASK, whichever comes first.
"""
import time

import anthropic

from config import (
    ANTHROPIC_API_KEY, MODEL, MAX_STEPS_PER_TASK,
    DISPLAY_WIDTH, DISPLAY_HEIGHT,
)
from sandbox_client import SandboxClient
from audit import AuditTrail, StepRecord
from verifier import verify_step

client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)

SYSTEM_PROMPT = """You are a careful computer-use operator. You control a real browser
in a sandboxed environment through screenshots and simulated mouse/keyboard actions.

Rules:
- Before every action, state in one short sentence what you expect to happen as a result
  (e.g. "This should open the dropdown menu" or "This should submit the form").
- Take actions one at a time and look at the resulting screenshot before deciding the next step.
- If a screenshot shows something unexpected (error, popup, wrong page), stop and adapt —
  do not blindly continue your original plan.
- When the task is fully and verifiably complete, call the task_complete tool with a summary.
- If you get stuck after several attempts and cannot complete the task, call task_complete
  with success=false and explain why.
"""

COMPUTER_TOOL = {
    "type": "computer_20250124",
    "name": "computer",
    "display_width_px": DISPLAY_WIDTH,
    "display_height_px": DISPLAY_HEIGHT,
    "display_number": 1,
}

TASK_COMPLETE_TOOL = {
    "name": "task_complete",
    "description": "Call this when the task is finished (successfully or not) to end the session.",
    "input_schema": {
        "type": "object",
        "properties": {
            "success": {"type": "boolean", "description": "Whether the task was completed successfully"},
            "summary": {"type": "string", "description": "Brief summary of what was done or why it failed"},
        },
        "required": ["success", "summary"],
    },
}


def _image_block(png_bytes: bytes) -> dict:
    import base64
    return {
        "type": "image",
        "source": {
            "type": "base64",
            "media_type": "image/png",
            "data": base64.standard_b64encode(png_bytes).decode("utf-8"),
        },
    }


def _execute_action(sandbox: SandboxClient, action_input: dict) -> None:
    """Translate a Claude computer-use action into a sandbox_client call."""
    action = action_input.get("action")
    coord = action_input.get("coordinate")

    if action == "screenshot":
        return  # handled by the caller taking a fresh screenshot regardless
    elif action == "left_click":
        sandbox.left_click(*coord)
    elif action == "double_click":
        sandbox.double_click(*coord)
    elif action == "right_click":
        sandbox.right_click(*coord)
    elif action == "mouse_move":
        sandbox.mouse_move(*coord)
    elif action == "left_click_drag":
        start = action_input.get("start_coordinate", coord)
        sandbox.drag(start[0], start[1], coord[0], coord[1])
    elif action == "type":
        sandbox.type_text(action_input.get("text", ""))
    elif action == "key":
        sandbox.key(action_input.get("text", ""))
    elif action == "scroll":
        direction = action_input.get("scroll_direction", "down")
        amount = action_input.get("scroll_amount", 3)
        sandbox.scroll(amount if direction == "down" else -amount)
    elif action == "wait":
        time.sleep(action_input.get("duration", 1))
    elif action == "cursor_position":
        pass
    else:
        raise ValueError(f"Unhandled action: {action}")


def run_task(task: str, start_url: str | None = None) -> AuditTrail:
    sandbox = SandboxClient()
    if not sandbox.health():
        raise RuntimeError("Sandbox is not reachable. Is the container running?")

    audit = AuditTrail(task=task)

    if start_url:
        sandbox.navigate(start_url)
        time.sleep(2)

    initial_shot = sandbox.screenshot()
    audit.save_screenshot(initial_shot, "step_000_initial")

    messages = [
        {
            "role": "user",
            "content": [
                {"type": "text", "text": f"Task: {task}"},
                _image_block(initial_shot),
            ],
        }
    ]

    step_number = 0
    outcome = "aborted"
    outcome_reason = "max steps reached"

    while step_number < MAX_STEPS_PER_TASK:
        response = client.beta.messages.create(
            model=MODEL,
            max_tokens=1024,
            system=SYSTEM_PROMPT,
            tools=[COMPUTER_TOOL, TASK_COMPLETE_TOOL],
            betas=["computer-use-2025-01-24"],
            messages=messages,
        )

        messages.append({"role": "assistant", "content": response.content})

        reasoning_text = " ".join(
            block.text for block in response.content if block.type == "text"
        ).strip()

        tool_use_blocks = [b for b in response.content if b.type == "tool_use"]

        if not tool_use_blocks:
            # Model responded with only text, no action — nudge it or treat as stall
            messages.append({
                "role": "user",
                "content": "Please continue by taking an action, or call task_complete if finished.",
            })
            continue

        tool_results = []
        done = False

        for block in tool_use_blocks:
            if block.name == "task_complete":
                outcome = "success" if block.input.get("success") else "failed"
                outcome_reason = block.input.get("summary", "")
                done = True
                break

            elif block.name == "computer":
                step_number += 1
                before_shot = sandbox.screenshot()

                try:
                    _execute_action(sandbox, block.input)
                except Exception as e:
                    tool_results.append({
                        "type": "tool_result",
                        "tool_use_id": block.id,
                        "content": f"Action failed to execute: {e}",
                        "is_error": True,
                    })
                    continue

                time.sleep(0.5)  # let UI settle
                after_shot = sandbox.screenshot()

                before_path = audit.save_screenshot(before_shot, f"step_{step_number:03d}_before")
                after_path = audit.save_screenshot(after_shot, f"step_{step_number:03d}_after")

                verified, verify_reasoning = verify_step(
                    before_shot, after_shot, block.input, reasoning_text or "no stated expectation"
                )

                audit.record_step(StepRecord(
                    step_number=step_number,
                    action=block.input,
                    reasoning=reasoning_text,
                    before_screenshot=before_path,
                    after_screenshot=after_path,
                    verified=verified,
                    verification_reasoning=verify_reasoning,
                ))

                note = "" if verified else f" [VERIFICATION NOTE: expected effect not confirmed — {verify_reasoning}]"
                tool_results.append({
                    "type": "tool_result",
                    "tool_use_id": block.id,
                    "content": [
                        {"type": "text", "text": f"Action executed.{note}"},
                        _image_block(after_shot),
                    ],
                })

        if done:
            audit.finish(outcome, outcome_reason)
            return audit

        messages.append({"role": "user", "content": tool_results})

    audit.finish(outcome, outcome_reason)
    return audit


if __name__ == "__main__":
    import sys
    task_arg = sys.argv[1] if len(sys.argv) > 1 else "Open a search engine and search for 'test'"
    url_arg = sys.argv[2] if len(sys.argv) > 2 else "https://www.google.com"
    result = run_task(task_arg, url_arg)
    print(f"Run finished: {result.outcome} — {result.outcome_reason}")
    print(f"Report: {result.dir}/report.html")
