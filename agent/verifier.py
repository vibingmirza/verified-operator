"""
Verification layer.

After the operator executes an action, we don't just assume it worked.
We ask a fresh Claude call, given the before screenshot, after screenshot,
and the stated expectation for that step, to judge whether the expected
change actually happened. This is the core trust mechanism: it catches
silent failures (click missed the button, page didn't load, form field
didn't accept input) that a naive "act and move on" loop would miss.
"""
import base64
import json

import anthropic

from config import ANTHROPIC_API_KEY, MODEL

client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)

VERIFIER_SYSTEM_PROMPT = """You are a strict QA verifier for an autonomous computer-use agent.
You will be shown a "before" screenshot, an "after" screenshot, the action that was taken,
and what the agent expected to happen as a result.

Judge ONLY whether the expected change is visibly present in the after screenshot.
Be skeptical: partial matches, unrelated changes, or ambiguous states should be marked as NOT verified.

Respond with ONLY valid JSON, no other text, in this exact shape:
{"verified": true|false, "reasoning": "one or two sentence explanation"}
"""


def verify_step(before_png: bytes, after_png: bytes, action: dict, expectation: str) -> tuple[bool, str]:
    """Returns (verified, reasoning)."""
    before_b64 = base64.standard_b64encode(before_png).decode("utf-8")
    after_b64 = base64.standard_b64encode(after_png).decode("utf-8")

    message = client.messages.create(
        model=MODEL,
        max_tokens=300,
        system=VERIFIER_SYSTEM_PROMPT,
        messages=[
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": f"Action taken: {json.dumps(action)}\nExpected result: {expectation}\n\nBefore:"},
                    {"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": before_b64}},
                    {"type": "text", "text": "After:"},
                    {"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": after_b64}},
                ],
            }
        ],
    )

    text = "".join(block.text for block in message.content if block.type == "text").strip()
    try:
        # Strip potential markdown fences defensively
        cleaned = text.replace("```json", "").replace("```", "").strip()
        parsed = json.loads(cleaned)
        return bool(parsed.get("verified", False)), parsed.get("reasoning", "")
    except (json.JSONDecodeError, AttributeError):
        return False, f"verifier returned unparseable response: {text[:200]}"
