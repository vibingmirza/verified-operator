"""
Gemini provider — lets the operator run entirely on Google's free API tier
instead of the paid Anthropic API.

Gemini doesn't have a built-in "computer use" tool the way Claude does, so
instead we show it the screenshot and ask it to respond with a small JSON
object describing one action at a time. This is a lower-level version of
the same idea: look, decide, act, repeat.
"""
import json
import time

import google.generativeai as genai

from config import GEMINI_API_KEY, GEMINI_MODEL

genai.configure(api_key=GEMINI_API_KEY)

DECISION_PROMPT = """You are a careful computer-use operator controlling a real browser
through screenshots and simulated mouse/keyboard actions on a {width}x{height} pixel screen.

Task: {task}

Recent history of actions already taken (most recent last):
{history}

Look at the attached current screenshot. Decide the SINGLE next action to take.

Rules:
- State a one-sentence expectation of what this action should visibly cause.
- Coordinates must be pixel positions within the {width}x{height} screen shown.
- If a screenshot shows something unexpected (popup, error, wrong page), adapt instead of
  blindly continuing.
- If the task is fully and verifiably complete, or you are stuck and cannot proceed after
  several attempts, set "done": true.

Respond with ONLY valid JSON, no markdown fences, no extra text, in exactly this shape:
{{
  "reasoning": "one sentence: what you expect this action to do",
  "done": false,
  "success": null,
  "summary": null,
  "action": {{
    "type": "left_click | double_click | right_click | type | key | scroll | wait",
    "x": 0,
    "y": 0,
    "text": "",
    "scroll_amount": 3
  }}
}}

If done is true, instead respond:
{{
  "reasoning": "final assessment",
  "done": true,
  "success": true or false,
  "summary": "brief summary of what was accomplished or why it failed",
  "action": null
}}
"""

VERIFY_PROMPT = """You are a strict QA verifier for an autonomous computer-use agent.
You are shown a "before" screenshot, an "after" screenshot, the action that was taken,
and what the agent expected to happen as a result.

Judge ONLY whether the expected change is visibly present in the after screenshot.
Be skeptical: partial matches, unrelated changes, or ambiguous states should be marked
as NOT verified.

Action taken: {action}
Expected result: {expectation}

Respond with ONLY valid JSON, no other text:
{{"verified": true or false, "reasoning": "one or two sentence explanation"}}
"""


def _image_part(png_bytes: bytes) -> dict:
    return {"mime_type": "image/png", "data": png_bytes}


def _call_gemini(prompt: str, images: list[bytes], retries: int = 3) -> dict:
    model = genai.GenerativeModel(GEMINI_MODEL)
    contents = [prompt] + [_image_part(img) for img in images]

    last_error = None
    for attempt in range(retries):
        try:
            response = model.generate_content(
                contents,
                generation_config={"response_mime_type": "application/json"},
            )
            text = response.text.strip().replace("```json", "").replace("```", "")
            return json.loads(text)
        except Exception as e:  # rate limits, transient errors, bad JSON
            last_error = e
            time.sleep(2 * (attempt + 1))
    raise RuntimeError(f"Gemini call failed after {retries} attempts: {last_error}")


def decide_action(task: str, screenshot_png: bytes, history: list[str], width: int, height: int) -> dict:
    history_text = "\n".join(f"- {h}" for h in history[-10:]) if history else "(none yet)"
    prompt = DECISION_PROMPT.format(task=task, history=history_text, width=width, height=height)
    return _call_gemini(prompt, [screenshot_png])


def verify_step_gemini(before_png: bytes, after_png: bytes, action: dict, expectation: str) -> tuple[bool, str]:
    prompt = VERIFY_PROMPT.format(action=json.dumps(action), expectation=expectation)
    try:
        result = _call_gemini(prompt, [before_png, after_png])
        return bool(result.get("verified", False)), result.get("reasoning", "")
    except Exception as e:
        return False, f"verifier error: {e}"
